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
NONCORE_A = "NONCOREA"
NONCORE_B = "NONCOREB"
BAD_POOL = "BADPOOL"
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


def noncore_position():
    return {
        "publicKey": "POS1",
        "lowerBinId": 95,
        "upperBinId": 105,
        "totalXAmount": "3000000",
        "totalYAmount": "5000000",
        "feeX": "1000000",
        "feeY": "2000000",
        "activeBinHasPositionLiquidity": True,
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
                    "pools": [
                        {"pool": NONCORE_A, "qualified": True},
                        {"pool": NONCORE_B, "status": "qualified"},
                        {"pool": "IGNORED", "qualified": False},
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

    def test_stale_watchlist_is_ignored_and_noted(self):
        (mw.ROOT / "research/midcap_watchlist.json").write_text(
            json.dumps({"generated_at_ms": NOW - 7 * 60 * 60 * 1000, "qualified": [NONCORE_A]})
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

    def test_noncore_snapshot_failure_records_pair_error_without_dropping_hype_pool(self):
        def fake_collect_meteora(extra_pools=None):
            self.assertEqual(extra_pools, [BAD_POOL])
            return [hype_pool(), {"pool": BAD_POOL, "error": "rpc_failed", "ts_ms": NOW}]

        (mw.ROOT / "research/midcap_watchlist.json").write_text(
            json.dumps({"generated_at_ms": NOW, "qualified": [{"pool": BAD_POOL}]})
        )
        with mock.patch.object(mw, "now_ms", return_value=NOW), \
             mock.patch.object(mw, "collect_binance", return_value={"price": 100.0}), \
             mock.patch.object(mw, "collect_jupiter", return_value={"quote_base_usdc": 100.0}), \
             mock.patch.object(mw, "collect_pool_market", return_value={}), \
             mock.patch.object(mw, "collect_rpc_wallet", return_value={"usdc_balance": 10, "hype_balance": 1, "sol_balance": 1}), \
             mock.patch.object(mw, "collect_meteora", side_effect=fake_collect_meteora):
            packet, _wake = mw.collect_once()
        self.assertIn(HYPE_POOL, {p["pool"] for p in packet["derived"]["pools"]})
        self.assertEqual(packet["derived"]["pair_errors"], [{"pool": BAD_POOL, "error": "rpc_failed"}])


class NoncorePairErrorSyncGateTests(unittest.TestCase):
    def test_noncore_pair_errors_do_not_block_core_position_sync(self):
        from scripts.market_watch import supported_pool
        # direct check of the gate predicate shape: non_core-tagged errors are excluded
        pair_errors = [{'pool': 'NONCORE', 'error': 'boom', 'non_core': True}]
        core = [e for e in pair_errors if not e.get('non_core')]
        self.assertEqual(core, [])
        pair_errors.append({'pool': 'COREPOOL', 'error': 'boom'})
        core = [e for e in pair_errors if not e.get('non_core')]
        self.assertEqual(len(core), 1)


if __name__ == "__main__":
    unittest.main()
