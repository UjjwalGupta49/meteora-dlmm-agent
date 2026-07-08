import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import equity_mark
from scripts import market_watch as mw


NOW = 1_700_000_000_000
HYPE_POOL = "HYPEPOOL"
NONCORE_A = "77777777777777777777777777777777"
NONCORE_B = "88888888888888888888888888888888"
BAD_POOL = "99999999999999999999999999999999"
NONCORE_MINT = "NonCoreMint111111111111111111111111111111111"


def stable_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def hype_pool(address=HYPE_POOL):
    return {
        "pool": address,
        "tokenX": {"mint": mw.BASE, "decimals": 9},
        "tokenY": {"mint": mw.QUOTE, "decimals": 6},
        "binStep": 20,
        "activeBin": {"binId": 100, "price": "100", "xAmount": "1000000000", "yAmount": "100000000"},
        "reserves": {"xAmount": {"raw": "10000000000"}, "yAmount": {"raw": "1000000000"}},
        "feeInfo": {"baseFeeRatePercentage": "0.2", "protocolFeePercentage": "0"},
        "dynamicFee": "0.2",
        "positions": [],
        "ts_ms": NOW,
    }


def noncore_pool(address=NONCORE_A, positions=None, price="2"):
    return {
        "pool": address,
        "tokenX": {"mint": NONCORE_MINT, "decimals": 6},
        "tokenY": {"mint": mw.QUOTE, "decimals": 6},
        "binStep": 20,
        "activeBin": {"binId": 100, "price": price, "xAmount": "1000000", "yAmount": "1000000"},
        "reserves": {"xAmount": {"raw": "10000000"}, "yAmount": {"raw": "20000000"}},
        "feeInfo": {"baseFeeRatePercentage": "0.2", "protocolFeePercentage": "0"},
        "dynamicFee": "0.2",
        "positions": positions or [],
        "ts_ms": NOW,
        "_non_core_pool": True,
    }


def noncore_position(lower=95, upper=105, active_liquidity=True):
    return {
        "publicKey": "POS1",
        "lowerBinId": lower,
        "upperBinId": upper,
        "totalXAmount": "3000000",
        "totalYAmount": "5000000",
        "feeX": "1000000",
        "feeY": "2000000",
        "activeBinHasPositionLiquidity": active_liquidity,
    }


class MarketWatchNonCoreTests(unittest.TestCase):
    def setUp(self):
        self.old_root = mw.ROOT
        self.tmp = tempfile.TemporaryDirectory()
        mw.ROOT = Path(self.tmp.name)
        for name in ("config", "state", "research", "history"):
            (mw.ROOT / name).mkdir()
        (mw.ROOT / "config/pools.json").write_text(json.dumps({"pools": [HYPE_POOL]}))
        (mw.ROOT / "config/trading_limits.json").write_text(
            json.dumps(
                {
                    "max_data_age_seconds": 180,
                    "max_source_price_disagreement_bps": 75,
                    "universe": {"allowed_mints": {"HYPE": mw.BASE, "USDC": mw.QUOTE}},
                }
            )
        )
        (mw.ROOT / "config/wake_conditions.json").write_text(
            json.dumps({"schema_version": 1, "enabled_conditions": [], "cooldown_seconds": 0})
        )
        (mw.ROOT / "state/open_positions.json").write_text("[]")
        (mw.ROOT / "state/pending_transactions.json").write_text("[]")

    def tearDown(self):
        mw.ROOT = self.old_root
        self.tmp.cleanup()

    def sources(self, meteora_rows):
        return {
            "market_data": {"ok": True, "data": {"price": 100.0}},
            "jupiter": {"ok": True, "data": {"quote_base_usdc": 100.0}},
            "pool_market": {"ok": True, "data": {}},
            "rpc_wallet_public": {"ok": True, "data": {"usdc_balance": 10, "hype_balance": 1, "sol_balance": 1}},
            "meteora": {"ok": True, "data": copy.deepcopy(meteora_rows)},
        }

    def run_collect(self, disable_noncore=False):
        def fake_collect_meteora(extra_pools=None):
            rows = [hype_pool()]
            for pool in extra_pools or []:
                rows.append(noncore_pool(pool))
            return rows

        patches = [
            mock.patch.object(mw, "now_ms", return_value=NOW),
            mock.patch.object(mw, "collect_binance", return_value={"price": 100.0}),
            mock.patch.object(mw, "collect_jupiter", return_value={"quote_base_usdc": 100.0}),
            mock.patch.object(mw, "collect_pool_market", return_value={}),
            mock.patch.object(mw, "collect_rpc_wallet", return_value={"usdc_balance": 10, "hype_balance": 1, "sol_balance": 1}),
            mock.patch.object(mw, "collect_meteora", side_effect=fake_collect_meteora),
        ]
        if disable_noncore:
            patches.append(mock.patch.object(mw, "noncore_pool_plan", return_value=([], None)))
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
            if disable_noncore:
                with patches[6]:
                    return mw.collect_once()
            return mw.collect_once()

    def test_missing_watchlist_no_noncore_positions_is_byte_identical(self):
        packet_a, wake_a = self.run_collect(disable_noncore=True)
        self.tearDown()
        self.setUp()
        packet_b, wake_b = self.run_collect(disable_noncore=False)
        self.assertEqual(stable_bytes(packet_a), stable_bytes(packet_b))
        self.assertEqual(stable_bytes(wake_a), stable_bytes(wake_b))

    def test_fresh_watchlist_qualified_pools_appear_in_derived_pools(self):
        (mw.ROOT / "research/midcap_watchlist.json").write_text(
            json.dumps(
                {
                    "generated_at_ms": NOW,
                    "qualified": [
                        {"pool": NONCORE_A},
                        {"pool": NONCORE_B},
                    ],
                }
            )
        )
        packet, _wake = self.run_collect()
        pools = {p["pool"]: p for p in packet["derived"]["pools"]}
        self.assertIn(NONCORE_A, pools)
        self.assertIn(NONCORE_B, pools)
        for address in (NONCORE_A, NONCORE_B):
            row = pools[address]
            self.assertTrue(row["pair_ok"])
            self.assertIn("tvl_usd", row)
            self.assertIn("fee_velocity_usd_per_hour", row)
            self.assertIn("active_bin_depth_usd", row)
            self.assertEqual(row["activeBin"]["price"], "2")
            self.assertTrue(row["non_core"])

    def test_watchlist_rejects_non_base58_pool_strings(self):
        (mw.ROOT / "research/midcap_watchlist.json").write_text(
            json.dumps({"generated_at_ms": NOW, "qualified": [{"pool": f"{NONCORE_A},{NONCORE_B}"}]})
        )
        pools, note = mw._midcap_watchlist_pools(NOW)
        self.assertEqual(pools, [])
        self.assertEqual(note["status"], "fresh")
        self.assertEqual(note["qualified_pools_used"], 0)

    def test_watchlist_skips_sol_quoted_rows_but_keeps_usdc_and_legacy_rows(self):
        (mw.ROOT / "research/midcap_watchlist.json").write_text(
            json.dumps(
                {
                    "generated_at_ms": NOW,
                    "qualified": [
                        {"pool": BAD_POOL, "quote_mint": "So11111111111111111111111111111111111111112"},
                        {"pool": NONCORE_A, "quote_mint": mw.QUOTE},
                        {"pool": NONCORE_B},
                    ],
                }
            )
        )
        pools, note = mw._midcap_watchlist_pools(NOW)
        self.assertEqual(pools, [NONCORE_A, NONCORE_B])
        self.assertEqual(note["status"], "fresh")
        self.assertEqual(note["qualified_pools_used"], 2)

    def test_stale_watchlist_is_ignored_and_noted(self):
        (mw.ROOT / "research/midcap_watchlist.json").write_text(
            json.dumps({"generated_at_ms": NOW - 7 * 60 * 60 * 1000, "qualified": [{"pool": NONCORE_A}]})
        )
        packet, _wake = self.run_collect()
        self.assertNotIn(NONCORE_A, {p["pool"] for p in packet["derived"]["pools"]})
        self.assertEqual(packet["derived"]["non_core_pool_watchlist"]["status"], "stale")

    def test_noncore_position_value_uses_pool_price_and_equity_sum(self):
        packet = {"schema_version": 1, "ts_ms": NOW, "sources": self.sources([noncore_pool(positions=[noncore_position()])])}
        packet["derived"] = mw.derive_packet(packet["sources"], [])
        pos = packet["derived"]["positions"][0]
        self.assertEqual(pos["pool"], NONCORE_A)
        self.assertAlmostEqual(pos["value_usd"], 11.0)
        self.assertAlmostEqual(pos["claimable_fee_usd"], 4.0)
        mark = equity_mark.compute_mark(packet)
        self.assertAlmostEqual(mark["positions_value_usd"], 11.0)
        self.assertAlmostEqual(mark["total_usd"], 125.0)
        self.assertAlmostEqual(packet["derived"]["inventory"]["hype_exposure_usd"], 100.0)
        self.assertAlmostEqual(mark["hype_exposure_usd"], 100.0)

    def test_noncore_pools_do_not_expand_core_fee_analytics(self):
        packet = {
            "ts_ms": NOW,
            "derived": {
                "base_price_usd": 100.0,
                "market": {},
                "pools": [
                    {"pool": HYPE_POOL, "pair_ok": True, "tvl_usd": 100.0, "fee_velocity_usd_per_hour": 1.0, "fee_per_dollar_per_hour": 0.01},
                    {"pool": NONCORE_A, "pair_ok": True, "non_core": True, "tvl_usd": 1000.0, "fee_velocity_usd_per_hour": 100.0, "fee_per_dollar_per_hour": 0.1},
                ],
                "positions": [],
            },
        }
        mw.add_histories(packet, None)
        self.assertEqual(packet["derived"]["short_history"]["tvl_usd"], [100.0])
        fg = packet["derived"]["fee_generation"]
        self.assertEqual(fg["pool_fee_velocity_usd_per_hour"], 1.0)
        self.assertEqual(fg["top_fee_pool"]["pool"], HYPE_POOL)
        self.assertEqual(fg["best_per_dollar_pool"]["pool"], HYPE_POOL)

    def test_missing_noncore_active_bin_price_records_pair_error(self):
        packet = {"schema_version": 1, "ts_ms": NOW, "sources": self.sources([noncore_pool(price=None)])}
        packet["derived"] = mw.derive_packet(packet["sources"], [])
        self.assertEqual(
            packet["derived"]["pair_errors"],
            [{"pool": NONCORE_A, "error": "missing_active_bin_price", "non_core": True}],
        )

    def test_noncore_snapshot_failure_syncs_only_when_pool_has_no_authoritative_position(self):
        def fake_subprocess_run(*_args, **_kwargs):
            return mock.Mock(
                returncode=0,
                stdout=json.dumps({"data": [hype_pool(), {"pool": BAD_POOL, "error": "rpc_failed", "ts_ms": NOW}]}),
                stderr="",
            )

        (mw.ROOT / "research/midcap_watchlist.json").write_text(
            json.dumps({"generated_at_ms": NOW, "qualified": [{"pool": BAD_POOL}]})
        )
        with mock.patch.dict("os.environ", {"SOLANA_PUBLIC_KEY": "Wallet111111111111111111111111111111111"}, clear=False), \
             mock.patch.object(mw, "now_ms", return_value=NOW), \
             mock.patch.object(mw, "collect_binance", return_value={"price": 100.0}), \
             mock.patch.object(mw, "collect_jupiter", return_value={"quote_base_usdc": 100.0}), \
             mock.patch.object(mw, "collect_pool_market", return_value={}), \
             mock.patch.object(mw, "collect_rpc_wallet", return_value={"usdc_balance": 10, "hype_balance": 1, "sol_balance": 1}), \
             mock.patch.object(mw, "resolve_node_binary", return_value="node"), \
             mock.patch.object(mw.subprocess, "run", side_effect=fake_subprocess_run):
            packet, _wake = mw.collect_once()
        self.assertIn(HYPE_POOL, {p["pool"] for p in packet["derived"]["pools"]})
        self.assertEqual(packet["derived"]["pair_errors"], [{"pool": BAD_POOL, "error": "rpc_failed", "non_core": True}])
        self.assertEqual(json.loads((mw.ROOT / "state/position_sync_status.json").read_text())["status"], "synced")

        held = dict(noncore_position())
        held.update({"pool": BAD_POOL, "position": "POS1", "tokenXMint": NONCORE_MINT, "tokenYMint": mw.QUOTE})
        (mw.ROOT / "state/open_positions.json").write_text(json.dumps([held]))
        with mock.patch.dict("os.environ", {"SOLANA_PUBLIC_KEY": "Wallet111111111111111111111111111111111"}, clear=False), \
             mock.patch.object(mw, "now_ms", return_value=NOW), \
             mock.patch.object(mw, "collect_binance", return_value={"price": 100.0}), \
             mock.patch.object(mw, "collect_jupiter", return_value={"quote_base_usdc": 100.0}), \
             mock.patch.object(mw, "collect_pool_market", return_value={}), \
             mock.patch.object(mw, "collect_rpc_wallet", return_value={"usdc_balance": 10, "hype_balance": 1, "sol_balance": 1}), \
             mock.patch.object(mw, "resolve_node_binary", return_value="node"), \
             mock.patch.object(mw.subprocess, "run", side_effect=fake_subprocess_run):
            mw.collect_once()
        self.assertEqual(json.loads((mw.ROOT / "state/position_sync_status.json").read_text())["status"], "unknown_block_exposure_increase")

    def test_noncore_position_range_wakes_fire(self):
        cases = [
            ("out_of_range", noncore_position(lower=101, upper=110)),
            ("position_near_edge", noncore_position(lower=99, upper=110)),
        ]
        for code, position in cases:
            with self.subTest(code=code):
                packet = {"schema_version": 1, "ts_ms": NOW, "sources": self.sources([noncore_pool(positions=[position])])}
                packet["derived"] = mw.derive_packet(packet["sources"], [])
                policy = mw.validate_policy({"schema_version": 1, "enabled_conditions": ["position_range_risk"], "cooldown_seconds": 0})
                wake = mw.evaluate(packet, policy, {}, apply_cd=False, external_state=False)
                self.assertIn(code, {r["code"] for r in wake["reasons"]})


    def test_noncore_position_read_error_blocks_sync_and_no_spurious_close(self):
        # A held non-core pool whose position read fails must produce a tagged
        # pair error (protected-set gate then blocks sync) and must not emit a
        # close event for the still-live position.
        from scripts import market_watch as mw
        pool_row = {
            '_non_core_pool': True,
            'pool': 'NCPOOL11111111111111111111111111111111111111'[:44],
            'tokenX': {'mint': 'NCMINT', 'decimals': 9},
            'tokenY': {'mint': mw.QUOTE, 'decimals': 6},
            'activeBin': {'binId': 5, 'price': '2.0', 'xAmount': '0', 'yAmount': '0'},
            'reserves': {'xAmount': {'raw': '0'}, 'yAmount': {'raw': '0'}},
            'positions': [{'error': 'rpc_read_failed', 'publicKey': 'NCPOS'}],
            'ts_ms': 1,
        }
        authoritative = [{'pool': pool_row['pool'], 'position': 'NCPOS', 'tokenXMint': 'NCMINT'}]
        sources = {'meteora': {'data': [pool_row]}, 'pool_market': {'data': {}}}
        pools, positions, closed, pair_errors, close_ids = mw.enrich_meteora(
            sources, 70.0, authoritative, True)
        tagged = [e for e in pair_errors if e.get('non_core') and e.get('error') == 'position_read_error']
        self.assertEqual(len(tagged), 1)
        self.assertEqual([p for p in positions if p.get('pool') == pool_row['pool']], [])
        self.assertEqual(closed, [])
        self.assertNotEqual(mw.core_pair_errors({'pair_errors': pair_errors,
                                                 'authoritative_positions': authoritative,
                                                 'positions': positions}), [])

    def test_noncore_pool_with_usdc_as_token_x_not_supported(self):
        from scripts import market_watch as mw
        self.assertFalse(mw.supported_pool({'tokenX': {'mint': mw.QUOTE}, 'tokenY': {'mint': 'OTHER'}}))
        self.assertTrue(mw.supported_pool({'tokenX': {'mint': 'OTHER'}, 'tokenY': {'mint': mw.QUOTE}}))


if __name__ == "__main__":
    unittest.main()
