import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import scripts.midcap_scan as ms

FIX = Path(__file__).parent / "fixtures" / "midcap_scan"
NOW_MS = 1783526400000
USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
HYPE = "98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g"
SOL = "So11111111111111111111111111111111111111112"


def fixture(name):
    return json.loads((FIX / name).read_text())


def config():
    return json.loads((Path(__file__).parents[1] / "config" / "midcap_scan.json").read_text())


def limits():
    return {
        "token_safety": {"min_age_hours": 12, "min_mcap_usd": 1000000},
        "universe": {
            "allowed_mints": {"HYPE": HYPE, "USDC": USDC},
            "gas_reserve_mint": {"SOL": SOL},
        },
    }


def passed_tokens():
    tokens, _ = ms.stage0_intake(fixture("tokens_toptraded.json"), limits(), NOW_MS)
    flow, _ = ms.stage1_flow(tokens, config())
    for token in flow:
        token["safety"] = {"passed": True, "reasons": [], "report_hash": "hash_" + token["symbol"]}
    return flow


def page_fetcher(page):
    return fixture(f"pools_page{page}.json")


class MidcapStageTests(unittest.TestCase):
    def test_stage1_rejection_reasons_are_individual(self):
        intake, intake_rejects = ms.stage0_intake(fixture("tokens_toptraded.json"), limits(), NOW_MS)
        flow, rejects = ms.stage1_flow(intake, config())
        self.assertEqual({token["symbol"] for token in flow}, {"PASS", "SECOND"})
        reasons = {(row["mint"], row["reason"]) for row in rejects}
        self.assertIn(("LowVolMint1111111111111111111111111111111", "low_organic_volume"), reasons)
        self.assertIn(("OneSidedMint11111111111111111111111111111", "buy_sell_ratio"), reasons)
        self.assertIn(("LowTraderMint1111111111111111111111111111", "low_traders"), reasons)
        self.assertIn(("TrendingMint11111111111111111111111111111", "price_change"), reasons)
        self.assertIn(("YoungMint1111111111111111111111111111111", "too_young"), {(row["mint"], row["reason"]) for row in intake_rejects})

    def test_stage3_projection_pagination_memory_and_best_pool(self):
        stats = ms.PoolScanStats()
        candidates, rejects, stats = ms.stage3_pools(passed_tokens(), config(), limits(), page_fetcher=page_fetcher, stats=stats)
        self.assertLessEqual(stats.max_intermediate_len, len(fixture("pools_page2.json")["data"]))
        self.assertEqual(stats.pages, 2)
        self.assertEqual(candidates[0]["pool"], "pool_pass_high")
        self.assertAlmostEqual(candidates[0]["projected_fee_tvl_pct_day"], 3.0)
        self.assertIn("pool_second_pass", [row["pool"] for row in candidates])
        reasons = {row["reason"] for row in rejects}
        self.assertIn("pool_tvl", reasons)
        self.assertIn("bin_step", reasons)
        self.assertIn("low_pool_fees", reasons)
        self.assertIn("low_projected_fee_tvl", reasons)
        weak = fixture("pools_page2.json")["data"][1]
        self.assertAlmostEqual(ms.pool_projection(weak)[0], 0.9)

    def test_stage4_fee_route_and_price_impact_rejections(self):
        base = {
            "acceleration": True,
            "base_fee_pct": 0.5,
            "fees_24h": 20000,
            "mcap": 10000000,
            "mint": "MintA",
            "pool": "pool_pass_high",
            "price_impact_bps": None,
            "projected_fee_tvl_pct_day": 2.0,
            "safety_report_hash": "hash",
            "symbol": "A",
            "trade_volume_24h": 4000000,
            "windows_partial": False,
        }
        high = dict(base, fees_24h=100000)
        low = dict(base, fees_24h=9000)
        miss = dict(base, mint="MintMiss")
        bad_impact = dict(base, mint="MintImpact")

        def quotes(_usdc, mint, _amount, direct):
            if mint == "MintMiss":
                return {"routePlan": [{"swapInfo": {"ammKey": "other"}}], "priceImpactPct": "0.001"}
            if mint == "MintImpact" and direct:
                return {"routePlan": [{"swapInfo": {"ammKey": "pool_pass_high"}}], "priceImpactPct": "0.003"}
            return fixture("quote_direct.json") if direct else fixture("quote_unrestricted.json")

        out, rejects = ms.stage4_verify([base, high, low, miss, bad_impact], config(), limits(), quote_fetcher=quotes)
        self.assertEqual([row["mint"] for row in out], ["MintA"])
        self.assertAlmostEqual(out[0]["price_impact_bps"], 15.0)
        self.assertEqual(
            [row["reason"] for row in rejects],
            ["fees_above_expected", "fees_below_expected", "not_in_unrestricted_route", "price_impact"],
        )

    def test_safety_gate_unavailable_fails_closed_at_qualification(self):
        tokens = passed_tokens()
        safe, rejects, notes = ms.stage2_safety(tokens, evaluator=None)
        self.assertEqual(safe, [])
        self.assertEqual(notes, ["safety_gate_unavailable"])
        self.assertTrue(all(row["reason"] == "gate_unavailable" for row in rejects))


class MidcapOutputTests(unittest.TestCase):
    def test_stage5_outputs_funnel_dedupe_atomic_and_held_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            watch = root / "research" / "midcap_watchlist.json"
            archive = root / "research" / "midcap_scans.jsonl"
            recs = root / "research" / "trade_recommendations.jsonl"
            recs.parent.mkdir(parents=True)
            recs.write_text(json.dumps({
                "kind": "consider_enter",
                "source": "midcap_scan",
                "pool": "pool_pass_high",
                "ts_ms": NOW_MS - 1000,
            }) + "\n")
            qualified = [{
                "acceleration": True,
                "base_fee_pct": 0.5,
                "bin_step": 80,
                "fees_24h": 30000,
                "mcap": 12000000,
                "mint": "PassMint111111111111111111111111111111111",
                "pool": "pool_pass_high",
                "price_impact_bps": 15.0,
                "projected_fee_tvl_pct_day": 3.0,
                "safety_report_hash": "hash_PASS",
                "symbol": "PASS",
                "tvl_usd": 1000000,
                "windows_partial": False,
            }]
            funnel = {"intake": 2, "flow": 2, "safety": 2, "pool": 1, "verify": 1, "qualified": 1}
            held_review = [{"pool": "held_pool", "projected_fee_tvl_pct_day": 0.8, "below_exit_bar": True}]
            ms.stage5_outputs(NOW_MS, funnel, qualified, [], config(), open_positions=[], held_pool_review=held_review, watchlist_path=watch, archive_path=archive, recommendations_path=recs)
            first = watch.read_text()
            ms.stage5_outputs(NOW_MS, funnel, qualified, [], config(), open_positions=[], held_pool_review=held_review, watchlist_path=watch, archive_path=archive, recommendations_path=recs)
            self.assertEqual(watch.read_text(), first)
            doc = json.loads(first)
            self.assertEqual(doc["funnel"], funnel)
            self.assertEqual(doc["held_pool_review"], held_review)
            self.assertEqual(len(recs.read_text().splitlines()), 1)
            self.assertEqual(len(archive.read_text().splitlines()), 2)

            old = json.dumps({"old": True}) + "\n"
            watch.write_text(old)
            with mock.patch.object(ms.os, "replace", side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    ms.write_json(watch, {"partial": True})
            self.assertEqual(watch.read_text(), old)

    def test_held_pool_review_flags_below_exit_bar(self):
        row = ms.collect_held_pool_review(config(), {"pool_hot_weak_12h"}, set(), page_fetcher=page_fetcher)
        self.assertEqual(row[0]["pool"], "pool_hot_weak_12h")
        self.assertTrue(row[0]["below_exit_bar"])
        self.assertAlmostEqual(row[0]["projected_fee_tvl_pct_day"], 0.9)

    def test_memory_smoke_stage3_keeps_at_most_page_size(self):
        cfg = dict(config(), min_projected_fee_tvl_pct_day=0.1)
        token = {
            "id": "SmokeMint11111111111111111111111111111111",
            "symbol": "SMOKE",
            "mcap": 20000000,
            "safety": {"passed": True, "reasons": [], "report_hash": "hash"},
        }

        def smoke_page(page):
            if page > 50:
                return {"data": [], "pagination": {"total_pages": 50}}
            rows = []
            for idx in range(100):
                rows.append({
                    "address": f"pool_{page}_{idx}",
                    "mint_x": token["id"] if idx == 0 else f"OtherMint{page}_{idx}",
                    "mint_y": USDC,
                    "bin_step": 80,
                    "base_fee_percentage": 0.5,
                    "liquidity": 1000000,
                    "fees_24h": 20000,
                    "trade_volume_24h": 4000000,
                    "fees": {"hour_24": 20000},
                })
            return {"data": rows, "pagination": {"total_pages": 50}}

        stats = ms.PoolScanStats()
        candidates, _rejects, stats = ms.stage3_pools([token], cfg, limits(), page_fetcher=smoke_page, stats=stats)
        self.assertEqual(stats.pages, 50)
        self.assertLessEqual(stats.max_intermediate_len, 100)
        self.assertEqual(len(candidates), 1)


if __name__ == "__main__":
    unittest.main()
