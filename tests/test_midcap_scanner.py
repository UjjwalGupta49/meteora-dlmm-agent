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
        "token_safety": {"min_age_hours": 48, "min_mcap_usd": 10000000},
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


def token_pools_fetcher(mint):
    if mint == "PassMint111111111111111111111111111111111":
        return fixture("dex_pass.json")
    if mint == "SecondMint111111111111111111111111111111":
        return fixture("dex_second.json")
    return {"pairs": []}


def pool_fetcher(address):
    return fixture(f"{address}.json")


class MidcapStageTests(unittest.TestCase):
    def test_stage0_excludes_lst_and_stable_tags(self):
        base = {
            "mcap": 12000000,
            "firstPool": {"createdAt": "2026-07-01T00:00:00Z"},
        }
        lst_token = {**base, "id": "LstMint111111111111111111111111111111111", "symbol": "LST", "tags": ["lst"]}
        stable_token = {**base, "id": "StableMint111111111111111111111111111111", "symbol": "STBL", "tags": ["stablecoin"]}
        no_tags = {**base, "id": "PlainMint11111111111111111111111111111111", "symbol": "PLAIN"}
        intake, rejects = ms.stage0_intake([lst_token, stable_token, no_tags], limits(), NOW_MS, config=config())
        self.assertEqual({token["symbol"] for token in intake}, {"PLAIN"})
        reasons = {(row["mint"], row["reason"]) for row in rejects}
        self.assertIn((lst_token["id"], "excluded_token_class"), reasons)
        self.assertIn((stable_token["id"], "excluded_token_class"), reasons)

    def test_stage0_absent_tags_not_excluded(self):
        token = {
            "id": "NoTagsMint1111111111111111111111111111111",
            "symbol": "NOTAGS",
            "mcap": 12000000,
            "firstPool": {"createdAt": "2026-07-01T00:00:00Z"},
        }
        intake, rejects = ms.stage0_intake([token], limits(), NOW_MS, config=config())
        self.assertEqual(len(intake), 1)
        self.assertEqual(intake[0]["symbol"], "NOTAGS")
        self.assertEqual(rejects, [])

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

    def test_stage1_missing_price_change_rejects(self):
        token = {
            "id": "NoPriceChangeMint111111111111111111111111",
            "symbol": "NOPC",
            "mcap": 12000000,
            "firstPool": {"createdAt": "2026-07-01T00:00:00Z"},
            "organicScoreLabel": "high",
            "stats24h": {
                "buyOrganicVolume": 3600000,
                "sellOrganicVolume": 3400000,
                "numTraders": 900,
            },
        }
        flow, rejects = ms.stage1_flow([token], config())
        self.assertEqual(flow, [])
        self.assertIn(("NoPriceChangeMint111111111111111111111111", "missing_price_change"), {(row["mint"], row["reason"]) for row in rejects})

    def test_stage3_projection_per_token_discovery_memory_and_best_pool(self):
        stats = ms.PoolScanStats()
        candidates, rejects, stats = ms.stage3_pools(passed_tokens(), config(), limits(), token_pools_fetcher=token_pools_fetcher, pool_fetcher=pool_fetcher, stats=stats)
        self.assertLessEqual(stats.max_intermediate_len, ms.DEXSCREENER_MAX_POOLS_PER_TOKEN)
        self.assertEqual(stats.pages, 2)
        self.assertEqual(candidates[0]["pool"], "pool_pass_high")
        self.assertEqual(candidates[0]["quote_mint"], SOL)
        self.assertIn("pool_pass_low", [row["pool"] for row in candidates])
        self.assertAlmostEqual(candidates[0]["projected_fee_tvl_pct_day"], 3.0)
        self.assertIn("pool_second_pass", [row["pool"] for row in candidates])
        self.assertTrue(all("quote_mint" in row for row in candidates))
        reasons = {row["reason"] for row in rejects}
        self.assertIn("pool_tvl", reasons)
        self.assertIn("bin_step", reasons)
        self.assertIn("low_pool_fees", reasons)
        self.assertIn("low_projected_fee_tvl", reasons)
        self.assertIn("candidate_not_token_x", reasons)
        weak = fixture("pool_hot_weak_12h.json")
        self.assertAlmostEqual(ms.pool_projection(weak)[0], 0.9)

    def test_stage3_http_failures_reject_and_continue(self):
        token = passed_tokens()[0]

        def token_fetch(_mint):
            return {"pairs": [{
                "chainId": "solana",
                "dexId": "meteora",
                "labels": ["DLMM"],
                "baseToken": {"address": token["id"]},
                "quoteToken": {"address": USDC},
                "pairAddress": "pool_pass_high",
                "volume": {"h24": 1},
            }]}

        def failing_pool(_address):
            raise RuntimeError("offline")

        candidates, rejects, _stats = ms.stage3_pools([token], config(), limits(), token_pools_fetcher=token_fetch, pool_fetcher=failing_pool)
        self.assertEqual(candidates, [])
        self.assertEqual([row["reason"] for row in rejects], ["pool_http"])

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
            "quote_mint": USDC,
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

    def test_stage4_sol_quoted_pool_skips_direct_depth_probe(self):
        candidate = {
            "acceleration": True,
            "base_fee_pct": 0.5,
            "fees_24h": 20000,
            "mcap": 10000000,
            "mint": "MintA",
            "pool": "pool_pass_high",
            "price_impact_bps": None,
            "projected_fee_tvl_pct_day": 2.0,
            "quote_mint": SOL,
            "safety_report_hash": "hash",
            "symbol": "A",
            "trade_volume_24h": 4000000,
            "windows_partial": False,
        }
        direct_flags = []

        def quotes(_usdc, _mint, _amount, direct):
            direct_flags.append(direct)
            if direct:
                raise AssertionError("SOL-quoted rows must not run direct depth probes")
            return {"routePlan": [{"swapInfo": {"ammKey": "pool_pass_high"}}], "priceImpactPct": "0.99"}

        out, rejects = ms.stage4_verify([candidate], config(), limits(), quote_fetcher=quotes)
        self.assertEqual(rejects, [])
        self.assertEqual(direct_flags, [False])
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0]["depth_unverified"])
        self.assertIsNone(out[0]["price_impact_bps"])

    def test_safety_gate_unavailable_fails_closed_at_qualification(self):
        tokens = passed_tokens()
        with mock.patch.object(ms, "import_token_evaluator", return_value=None):
            safe, rejects, notes = ms.stage2_safety(tokens, evaluator=None)
        self.assertEqual(safe, [])
        self.assertEqual(notes, ["safety_gate_unavailable"])
        self.assertTrue(all(row["reason"] == "gate_unavailable" for row in rejects))

    def test_scan_once_lets_safety_gate_load_own_config(self):
        seen_configs = []

        def evaluator(_mint, http=None, now_ms=None, config=None):
            seen_configs.append(config)
            return {"passed": True, "reasons": [], "report_hash": "hash"}

        with mock.patch.object(ms, "load_config", return_value=config()), \
             mock.patch.object(ms, "load_trading_limits", return_value=limits()), \
             mock.patch.object(ms, "fetch_intake_tokens", return_value=[fixture("tokens_toptraded.json")[0]]), \
             mock.patch.object(ms, "stage3_pools", return_value=([], [], ms.PoolScanStats())), \
             mock.patch.object(ms, "stage4_verify", return_value=([], [])), \
             mock.patch.object(ms, "load_open_positions", return_value=[]), \
             mock.patch.object(ms, "stage5_outputs"):
            ms.scan_once(ts_ms=NOW_MS, evaluator=evaluator)

        self.assertEqual(seen_configs, [None])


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
                "price_impact_bps": None,
                "projected_fee_tvl_pct_day": 3.0,
                "quote_mint": SOL,
                "depth_unverified": True,
                "safety_report_hash": "hash_PASS",
                "symbol": "PASS",
                "trade_volume_24h": 6000000,
                "tvl_usd": 1000000,
                "windows_partial": False,
            }, {
                "acceleration": True,
                "base_fee_pct": 0.5,
                "bin_step": 80,
                "fees_24h": 20000,
                "mcap": 13000000,
                "mint": "SecondMint111111111111111111111111111111",
                "pool": "pool_second_pass",
                "price_impact_bps": 12.0,
                "projected_fee_tvl_pct_day": 2.0,
                "quote_mint": USDC,
                "safety_report_hash": "hash_SECOND",
                "symbol": "SECOND",
                "trade_volume_24h": 4000000,
                "tvl_usd": 1000000,
                "windows_partial": False,
            }]
            funnel = {"intake": 2, "flow": 2, "safety": 2, "pool": 2, "verify": 2, "qualified": 2}
            held_review = [{"pool": "held_pool", "projected_fee_tvl_pct_day": 0.8, "below_exit_bar": True}]
            ms.stage5_outputs(NOW_MS, funnel, qualified, [], config(), open_positions=[], held_pool_review=held_review, watchlist_path=watch, archive_path=archive, recommendations_path=recs)
            first = watch.read_text()
            ms.stage5_outputs(NOW_MS, funnel, qualified, [], config(), open_positions=[], held_pool_review=held_review, watchlist_path=watch, archive_path=archive, recommendations_path=recs)
            self.assertEqual(watch.read_text(), first)
            doc = json.loads(first)
            self.assertEqual(doc["funnel"], funnel)
            self.assertEqual(doc["held_pool_review"], held_review)
            self.assertTrue(all("trade_volume_24h" not in row for row in doc["qualified"]))
            self.assertEqual({row["quote_mint"] for row in doc["qualified"]}, {USDC, SOL})
            sol_rows = [row for row in doc["qualified"] if row["quote_mint"] == SOL]
            self.assertEqual(sol_rows[0]["price_impact_bps"], None)
            self.assertTrue(sol_rows[0]["depth_unverified"])
            rec_rows = [json.loads(line) for line in recs.read_text().splitlines()]
            self.assertEqual(len(rec_rows), 2)
            self.assertEqual(rec_rows[1]["status"], "active")
            self.assertEqual(rec_rows[1]["recommended_action"], "consider_enter")
            self.assertEqual(rec_rows[1]["pool"], "pool_second_pass")
            self.assertEqual(rec_rows[1]["quote_mint"], USDC)
            self.assertIsInstance(rec_rows[1]["expires_at_ms"], int)
            self.assertEqual(len(archive.read_text().splitlines()), 2)

            old = json.dumps({"old": True}) + "\n"
            watch.write_text(old)
            with mock.patch.object(ms.os, "replace", side_effect=RuntimeError("boom")):
                with self.assertRaises(RuntimeError):
                    ms.write_json(watch, {"partial": True})
            self.assertEqual(watch.read_text(), old)

    def test_held_pool_review_flags_below_exit_bar(self):
        row = ms.collect_held_pool_review(config(), {"pool_hot_weak_12h"}, set(), pool_fetcher=pool_fetcher)
        self.assertEqual(row[0]["pool"], "pool_hot_weak_12h")
        self.assertTrue(row[0]["below_exit_bar"])
        self.assertAlmostEqual(row[0]["projected_fee_tvl_pct_day"], 0.9)

    def test_held_pool_review_fetch_failure_is_unmeasured(self):
        def failing_pool(_address):
            raise RuntimeError("offline")

        row = ms.collect_held_pool_review(config(), {"held_pool"}, set(), pool_fetcher=failing_pool)
        self.assertEqual(row, [{"below_exit_bar": None, "pool": "held_pool", "projected_fee_tvl_pct_day": None}])

    def test_memory_smoke_stage3_keeps_at_most_token_pool_limit(self):
        cfg = dict(config(), min_projected_fee_tvl_pct_day=0.1)
        token = {
            "id": "SmokeMint11111111111111111111111111111111",
            "symbol": "SMOKE",
            "mcap": 20000000,
            "safety": {"passed": True, "reasons": [], "report_hash": "hash"},
        }

        def smoke_token_pools(_mint):
            pairs = []
            for idx in range(100):
                pairs.append({
                    "chainId": "solana",
                    "dexId": "meteora",
                    "labels": ["DLMM"],
                    "baseToken": {"address": token["id"]},
                    "quoteToken": {"address": USDC},
                    "pairAddress": f"pool_1_{idx}",
                    "volume": {"h24": 1000 - idx},
                })
            return {"pairs": pairs}

        def smoke_pool(address):
            return {
                "address": address,
                "is_blacklisted": False,
                "tvl": 1000000,
                "token_x": {"address": token["id"], "decimals": 6, "price": 1},
                "token_y": {"address": USDC, "decimals": 6, "price": 1},
                "pool_config": {"bin_step": 80, "base_fee_pct": 0.5, "max_fee_pct": 2, "protocol_fee_pct": 5},
                "fees": {"24h": 20000},
                "volume": {"24h": 4000000},
            }

        stats = ms.PoolScanStats()
        candidates, _rejects, stats = ms.stage3_pools([token], cfg, limits(), token_pools_fetcher=smoke_token_pools, pool_fetcher=smoke_pool, stats=stats)
        self.assertEqual(stats.pages, 1)
        self.assertLessEqual(stats.max_intermediate_len, ms.DEXSCREENER_MAX_POOLS_PER_TOKEN)
        self.assertEqual(len(candidates), 1)

    def test_stage3_keeps_best_pool_per_token_quote_side(self):
        cfg = dict(config(), min_projected_fee_tvl_pct_day=0.1, max_qualified=5)
        token = {
            "id": "SplitMint11111111111111111111111111111111",
            "symbol": "SPLIT",
            "mcap": 20000000,
            "safety": {"passed": True, "reasons": [], "report_hash": "hash"},
        }

        def split_token_pools(_mint):
            return {
                "pairs": [
                    {"chainId": "solana", "dexId": "meteora", "labels": ["DLMM"], "baseToken": {"address": token["id"]}, "quoteToken": {"address": USDC}, "pairAddress": "pool_usdc_low", "volume": {"h24": 5000}},
                    {"chainId": "solana", "dexId": "meteora", "labels": ["DLMM"], "baseToken": {"address": token["id"]}, "quoteToken": {"address": USDC}, "pairAddress": "pool_usdc_high", "volume": {"h24": 4000}},
                    {"chainId": "solana", "dexId": "meteora", "labels": ["DLMM"], "baseToken": {"address": token["id"]}, "quoteToken": {"address": SOL}, "pairAddress": "pool_sol_low", "volume": {"h24": 3000}},
                    {"chainId": "solana", "dexId": "meteora", "labels": ["DLMM"], "baseToken": {"address": token["id"]}, "quoteToken": {"address": SOL}, "pairAddress": "pool_sol_high", "volume": {"h24": 2000}},
                ]
            }

        def split_pool(address):
            quote = USDC if "usdc" in address else SOL
            fees = 30000 if address.endswith("high") else 10000
            return {
                "address": address,
                "is_blacklisted": False,
                "tvl": 1000000,
                "token_x": {"address": token["id"], "decimals": 6, "price": 1},
                "token_y": {"address": quote, "decimals": 6, "price": 1},
                "pool_config": {"bin_step": 80, "base_fee_pct": 0.5},
                "fees": {"24h": fees},
                "volume": {"24h": 4000000},
            }

        candidates, _rejects, _stats = ms.stage3_pools([token], cfg, limits(), token_pools_fetcher=split_token_pools, pool_fetcher=split_pool)
        self.assertEqual({row["pool"] for row in candidates}, {"pool_usdc_high", "pool_sol_high"})
        self.assertEqual({row["quote_mint"] for row in candidates}, {USDC, SOL})

    def test_defaults_match_token_safety_bars(self):
        self.assertEqual(ms.DEFAULT_MIN_AGE_HOURS, 48)
        self.assertEqual(ms.DEFAULT_MIN_MCAP_USD, 10_000_000)


if __name__ == "__main__":
    unittest.main()
