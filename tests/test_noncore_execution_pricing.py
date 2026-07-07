import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import scripts.execution as ex


NONCORE = "NonCoreMint11111111111111111111111111111"


class NoncoreExecutionPricingTests(unittest.TestCase):
    def setUp(self):
        self.old_root = ex.ROOT
        self.old_pub = os.environ.get("SOLANA_PUBLIC_KEY")
        os.environ["SOLANA_PUBLIC_KEY"] = "PUB"
        self.td = tempfile.TemporaryDirectory()
        ex.ROOT = Path(self.td.name)
        for name in ("config", "state", "logs", "history"):
            (ex.ROOT / name).mkdir()
        limits = {
            "max_usd_per_position": 250,
            "emergency_stop_path": "state/emergency_stop",
            "max_data_age_seconds": 180,
            "max_source_price_disagreement_bps": 75,
            "min_sol_fee_reserve": 0,
            "universe": {"allowed_mints": {"HYPE": ex.HYPE, "USDC": ex.USDC}},
        }
        (ex.ROOT / "config/trading_limits.json").write_text(json.dumps(limits))
        (ex.ROOT / "state/open_positions.json").write_text("[]")
        (ex.ROOT / "state/pending_transactions.json").write_text("[]")
        (ex.ROOT / "state/position_sync_status.json").write_text('{"status":"synced"}')
        self.write_packet([self.noncore_pool(), self.hype_pool()])

    def tearDown(self):
        ex.ROOT = self.old_root
        self.td.cleanup()
        if self.old_pub is None:
            os.environ.pop("SOLANA_PUBLIC_KEY", None)
        else:
            os.environ["SOLANA_PUBLIC_KEY"] = self.old_pub

    def hype_pool(self):
        return {
            "pool": "HYPE_POOL",
            "pair_ok": True,
            "tokenX": {"mint": ex.HYPE, "decimals": 9},
            "tokenY": {"mint": ex.USDC, "decimals": 6},
            "activeBin": {"price": "100"},
        }

    def noncore_pool(self, **patch):
        row = {
            "pool": "NONCORE_POOL",
            "pair_ok": True,
            "tokenX": {"mint": NONCORE, "decimals": 6},
            "tokenY": {"mint": ex.USDC, "decimals": 6},
            "activeBin": {"price": "4.20"},
        }
        row.update(patch)
        return row

    def write_packet(self, pools):
        packet = {
            "ts_ms": int(time.time() * 1000),
            "derived": {
                "price_source_disagreement_bps": 0,
                "pair_errors": [],
                "base_price_usd": 100,
                "wallet": {"sol_balance": 1, "base_balance": 10, "usdc_balance": 1000},
                "pools": pools,
                "positions": [],
            },
        }
        (ex.ROOT / "state/latest_market_packet.json").write_text(json.dumps(packet))

    def test_noncore_exposure_uses_active_bin_price(self):
        exposure = ex.exposure_for_enter("NONCORE_POOL", 2_500_000, 10_000_000)
        self.assertEqual(exposure, 20.5)

    def test_noncore_price_fail_closed_cases(self):
        cases = [
            ("missing_active_bin", self.noncore_pool(activeBin=None)),
            ("missing_price", self.noncore_pool(activeBin={})),
            ("garbage_price", self.noncore_pool(activeBin={"price": "nope"})),
            ("zero_price", self.noncore_pool(activeBin={"price": 0})),
        ]
        for name, pool in cases:
            with self.subTest(name=name):
                self.write_packet([pool])
                with self.assertRaisesRegex(RuntimeError, "noncore_price_unavailable"):
                    ex.exposure_for_enter("NONCORE_POOL", 1, 0)

    def test_sol_quoted_noncore_pool_fails_closed(self):
        pool = self.noncore_pool(tokenY={"mint": ex.SOL, "decimals": 9}, pair_ok=False)
        self.write_packet([pool])
        with self.assertRaisesRegex(RuntimeError, "noncore_quote_not_usdc"):
            ex.exposure_for_enter("NONCORE_POOL", 1, 0)

    def test_pool_absent_from_packet_fails_closed(self):
        self.write_packet([])
        with self.assertRaisesRegex(RuntimeError, "pool_not_in_packet"):
            ex.exposure_for_enter("NONCORE_POOL", 1, 0)

    def test_hype_pool_exposure_matches_existing_token_value_arithmetic(self):
        exposure = ex.exposure_for_enter("HYPE_POOL", 1_250_000_000, 7_500_000)
        expected = ex.token_value(ex.HYPE, 1_250_000_000, 9, 100) + ex.token_value(ex.USDC, 7_500_000, 6, 100)
        self.assertEqual(exposure, expected)

    def test_token_safety_runs_after_noncore_exposure_succeeds(self):
        argv = [
            "execution.py",
            "enter",
            "--pool",
            "NONCORE_POOL",
            "--total-x-amount",
            "2500000",
            "--total-y-amount",
            "10000000",
            "--strategy-id",
            "midcap_quote_ladder_lp",
            "--prediction",
            "position fee velocity >= $0.5/h within 6h else close",
            "--min-bin-id",
            "10",
            "--max-bin-id",
            "19",
        ]
        verdict = {"passed": True, "reasons": [], "report_hash": "hash"}
        with mock.patch.object(sys, "argv", argv), mock.patch.object(
            ex, "wallet_balance_check"
        ) as wallet_check, mock.patch.object(
            ex, "execute_with_intent", return_value={"ok": True, "submitted": False}
        ), mock.patch(
            "scripts.token_safety.evaluate_token", return_value=verdict
        ) as evaluate_token, contextlib.redirect_stdout(io.StringIO()):
            ex.main()
        evaluate_token.assert_called_once_with(NONCORE)
        wallet_check.assert_any_call(2_500_000, NONCORE)
        wallet_check.assert_any_call(10_000_000, ex.USDC)

    def test_wallet_balance_check_reads_arbitrary_mint_accounts(self):
        response = {
            "result": {
                "value": [
                    {"account": {"data": {"parsed": {"info": {"tokenAmount": {"amount": "100"}}}}}},
                    {"account": {"data": {"parsed": {"info": {"tokenAmount": {"amount": "25"}}}}}},
                ]
            }
        }
        with mock.patch.object(ex, "rpc_call", return_value=response):
            ex.wallet_balance_check(125, NONCORE)
        with mock.patch.object(ex, "rpc_call", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "amount_exceeds_token_balance"):
                ex.wallet_balance_check(126, NONCORE)

    def test_wallet_balance_check_fails_closed_on_unreadable_arbitrary_mint(self):
        with mock.patch.object(ex, "rpc_call", side_effect=RuntimeError("rpc_down")):
            with self.assertRaisesRegex(RuntimeError, "wallet_balance_unreadable"):
                ex.wallet_balance_check(1, NONCORE)


    def test_noncore_pair_errors_do_not_trip_packet_freshness(self):
        import time as _time
        from unittest import mock
        from scripts import execution
        fresh_packet = {
            "ts_ms": int(_time.time() * 1000),
            "derived": {
                "pair_errors": [{"pool": "NONCORE", "error": "boom", "non_core": True}],
                "price_source_disagreement_bps": 0,
            },
        }
        with mock.patch.object(execution, "packet", return_value=fresh_packet), \
             mock.patch.object(execution, "limits", return_value={"max_data_age_seconds": 180, "max_source_price_disagreement_bps": 75}):
            execution.assert_packet_fresh()  # must not raise
            fresh_packet["derived"]["pair_errors"].append({"pool": "CORE", "error": "boom"})
            with self.assertRaises(RuntimeError) as ctx:
                execution.assert_packet_fresh()
            self.assertIn("wrong_pair_configured", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
