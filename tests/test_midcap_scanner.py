import json
import tempfile
import unittest
from datetime import datetime, timezone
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


def created_at_hours_ago(hours):
    return datetime.fromtimestamp((NOW_MS - hours * 60 * 60 * 1000) / 1000, timezone.utc).isoformat().replace("+00:00", "Z")


def scan_token(symbol, age_hours, mcap, buy_volume, sell_volume, price_change=4, label="high"):
    return {
        "id": f"{symbol}Mint11111111111111111111111111111111",
        "symbol": symbol,
        "mcap": mcap,
        "firstPool": {"createdAt": created_at_hours_ago(age_hours)},
        "organicScoreLabel": label,
        "stats24h": {
            "buyVolume": buy_volume,
            "sellVolume": sell_volume,
            "numTraders": 900,
            "priceChange": price_change,
        },
    }


def limits():
    return {
        "token_safety": {"min_age_hours": 48, "min_mcap_usd": 10000000},
        "universe": {
            "allowed_mints": {"HYPE": HYPE, "USDC": USDC},
            "gas_reserve_mint": {"SOL": SOL},
        },
    }


def passed_tokens():
    tokens, _ = ms.stage0_intake(fixture("tokens_toptraded.json"), limits(), NOW_MS, config=config())
    flow, _ = ms.stage1_flow(tokens, config())
    flow = [token for token in flow if token["id"] in {"PassMint111111111111111111111111111111111", "SecondMint111111111111111111111111111111"}]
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

    def test_stage0_uses_config_intake_age_mcap_and_classifies(self):
        old_limits = {
            **limits(),
            "token_safety": {"min_age_hours": 48, "min_mcap_usd": 10000000},
        }
        age_30h = scan_token("AGE30", 30, 6000000, 6000000, 6000000)
        age_20h = scan_token("AGE20", 20, 6000000, 6000000, 6000000)
        low_mcap = scan_token("LOWMCAP", 30, 4000000, 6000000, 6000000)
        intake, rejects = ms.stage0_intake([age_30h, age_20h, low_mcap], old_limits, NOW_MS, config=config())
        self.assertEqual([token["symbol"] for token in intake], ["AGE30"])
        self.assertEqual(intake[0]["token_class"], "narrative")
        self.assertIn((age_20h["id"], "too_young"), {(row["mint"], row["reason"]) for row in rejects})
        self.assertIn((low_mcap["id"], "low_mcap"), {(row["mint"], row["reason"]) for row in rejects})

    def test_stage1_rejection_reasons_are_individual(self):
        intake, intake_rejects = ms.stage0_intake(fixture("tokens_toptraded.json"), limits(), NOW_MS, config=config())
        flow, rejects = ms.stage1_flow(intake, config())
        self.assertEqual({token["symbol"] for token in flow}, {"PASS", "SECOND", "TREND"})
        reasons = {(row["mint"], row["reason"]) for row in rejects}
        self.assertIn(("LowVolMint1111111111111111111111111111111", "low_raw_volume"), reasons)
        self.assertIn(("OneSidedMint11111111111111111111111111111", "buy_sell_ratio"), reasons)
        self.assertIn(("LowTraderMint1111111111111111111111111111", "low_traders"), reasons)
        self.assertIn(("YoungMint1111111111111111111111111111111", "too_young"), {(row["mint"], row["reason"]) for row in intake_rejects})

    def test_stage1_applies_class_raw_volume_and_mcap_bars(self):
        narrative_pass = scan_token("NARRPASS", 72, 6000000, 6000000, 6000000)
        narrative_low_volume = scan_token("NARRLOW", 72, 6000000, 4000000, 4000000)
        runner_low_mcap = scan_token("RUNLOWMC", 30 * 24, 8000000, 6000000, 6000000)
        intake, intake_rejects = ms.stage0_intake([narrative_pass, narrative_low_volume, runner_low_mcap], limits(), NOW_MS, config=config())
        self.assertEqual(intake_rejects, [])
        flow, rejects = ms.stage1_flow(intake, config())
        self.assertEqual([token["symbol"] for token in flow], ["NARRPASS"])
        self.assertEqual(flow[0]["token_class"], "narrative")
        reasons = {(row["mint"], row["reason"]) for row in rejects}
        self.assertIn((narrative_low_volume["id"], "low_raw_volume"), reasons)
        self.assertIn((runner_low_mcap["id"], "mcap_below_class_minimum"), reasons)

    def test_stage1_price_pump_only_rejects_positive_pumps(self):
        dumped = scan_token("DUMPED", 30 * 24, 12000000, 2000000, 2000000, price_change=-40)
        pumped = scan_token("PUMPED", 30 * 24, 12000000, 2000000, 2000000, price_change=60)
        intake, _rejects = ms.stage0_intake([dumped, pumped], limits(), NOW_MS, config=config())
        flow, rejects = ms.stage1_flow(intake, config())
        self.assertEqual([token["symbol"] for token in flow], ["DUMPED"])
        self.assertIn((pumped["id"], "price_pumped"), {(row["mint"], row["reason"]) for row in rejects})

    def test_stage1_low_organic_score_label_is_informational(self):
        token = scan_token("LOWLABEL", 30 * 24, 12000000, 2000000, 2000000, label="low")
        intake, _rejects = ms.stage0_intake([token], limits(), NOW_MS, config=config())
        flow, rejects = ms.stage1_flow(intake, config())
        self.assertEqual([row["symbol"] for row in flow], ["LOWLABEL"])
        self.assertEqual(flow[0]["organic_score_label"], "low")
        self.assertNotIn("organic_score_label", {row["reason"] for row in rejects})

    def test_class_boundary_exactly_seven_days_is_runner(self):
        token = scan_token("EDGE", 7 * 24, 12000000, 4000000, 4000000)
        intake, _ = ms.stage0_intake([token], limits(), NOW_MS, config=config())
        self.assertEqual(intake[0]["token_class"], "runner")
        just_under = scan_token("UNDER", 7 * 24 - 1, 12000000, 12000000, 12000000)
        intake, _ = ms.stage0_intake([just_under], limits(), NOW_MS, config=config())
        self.assertEqual(intake[0]["token_class"], "narrative")

    def test_missing_classes_config_falls_back_to_backstops_not_zero(self):
        # config/midcap_scan.json is reflection-editable; a mangled classes
        # section must degrade to DEFAULT_CLASS_BARS, never to zero bars.
        cfg = config()
        del cfg["classes"]
        token = scan_token("TINY", 30, 6000000, 30000, 20000)  # $50k raw volume
        intake, _ = ms.stage0_intake([token], limits(), NOW_MS, config=cfg)
        self.assertEqual(intake[0]["token_class"], "narrative")
        flow, rejects = ms.stage1_flow(intake, cfg)
        self.assertEqual(flow, [])
        reasons = {row["reason"] for row in rejects}
        self.assertIn("low_raw_volume", reasons)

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
        self.assertEqual(candidates[0]["pool"], "pool_tvl_low")
        self.assertEqual(candidates[0]["quote_mint"], USDC)
        self.assertIn("pool_pass_high", [row["pool"] for row in candidates])
        self.assertAlmostEqual(candidates[0]["projected_fee_tvl_pct_day"], 4.000008000016)
        self.assertIn("pool_second_pass", [row["pool"] for row in candidates])
        self.assertTrue(all("quote_mint" in row for row in candidates))
        reasons = {row["reason"] for row in rejects}
        self.assertIn("pool_tvl", reasons)
        self.assertIn("bin_step", reasons)
        self.assertIn("low_projected_fee_tvl", reasons)
        self.assertIn("candidate_not_token_x", reasons)
        weak = fixture("pool_hot_weak_12h.json")
        self.assertAlmostEqual(ms.pool_projection(weak)[0], 0.9)

    def test_stage3_projection_bar_is_class_specific(self):
        narrative = {
            "id": "NarrativeMint1111111111111111111111111111",
            "symbol": "NARR",
            "mcap": 6000000,
            "token_class": "narrative",
            "organic_score_label": "high",
            "safety": {"passed": True, "reasons": [], "report_hash": "hash_NARR"},
        }
        runner = {
            "id": "RunnerMint111111111111111111111111111111",
            "symbol": "RUN",
            "mcap": 12000000,
            "token_class": "runner",
            "organic_score_label": "medium",
            "safety": {"passed": True, "reasons": [], "report_hash": "hash_RUN"},
        }

        def token_fetch(mint):
            return {"pairs": [{
                "chainId": "solana",
                "dexId": "meteora",
                "labels": ["DLMM"],
                "baseToken": {"address": mint},
                "quoteToken": {"address": USDC},
                "pairAddress": "pool_" + mint[:4],
                "volume": {"h24": 4000000},
            }]}

        def pool_fetch(address):
            mint = narrative["id"] if address == "pool_Narr" else runner["id"]
            fees_24h = 25000 if mint == narrative["id"] else 16000
            return {
                "address": address,
                "is_blacklisted": False,
                "tvl": 1000000,
                "token_x": {"address": mint, "decimals": 6, "price": 1},
                "token_y": {"address": USDC, "decimals": 6, "price": 1},
                "pool_config": {"bin_step": 80, "base_fee_pct": 0.5},
                "fees": {"24h": fees_24h},
                "volume": {"24h": 4000000},
            }

        candidates, rejects, _stats = ms.stage3_pools([narrative, runner], config(), limits(), token_pools_fetcher=token_fetch, pool_fetcher=pool_fetch)
        self.assertEqual([row["symbol"] for row in candidates], ["RUN"])
        self.assertAlmostEqual(candidates[0]["projected_fee_tvl_pct_day"], 1.6)
        self.assertEqual(candidates[0]["token_class"], "runner")
        self.assertIn((narrative["id"], "low_projected_fee_tvl"), {(row["mint"], row["reason"]) for row in rejects})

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
        no_route = dict(base, mint="MintNoRoute")
        bad_impact = dict(base, mint="MintImpact")

        def quotes(_usdc, mint, _amount, direct):
            if mint == "MintMiss":
                return {"routePlan": [{"swapInfo": {"ammKey": "other"}}], "priceImpactPct": "0.001"}
            if mint == "MintNoRoute":
                return {"routePlan": [], "priceImpactPct": None}
            if mint == "MintImpact" and direct:
                return {"routePlan": [{"swapInfo": {"ammKey": "pool_pass_high"}}], "priceImpactPct": "0.003"}
            return fixture("quote_direct.json") if direct else fixture("quote_unrestricted.json")

        out, rejects = ms.stage4_verify([base, high, low, miss, no_route, bad_impact], config(), limits(), quote_fetcher=quotes)
        self.assertEqual([row["mint"] for row in out], ["MintA", "MintMiss"])
        self.assertAlmostEqual(out[0]["price_impact_bps"], 15.0)
        self.assertTrue(out[0]["pool_in_route"])
        self.assertFalse(out[1]["pool_in_route"])  # informational: router prefers another pool
        self.assertEqual(
            [row["reason"] for row in rejects],
            ["fees_above_expected", "fees_below_expected", "token_not_routable", "price_impact"],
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
                "net_pnl_stop_pct": -10,
                "organic_score_label": "high",
                "pool": "pool_pass_high",
                "price_impact_bps": None,
                "projected_fee_tvl_pct_day": 3.0,
                "quote_mint": SOL,
                "recommended_max_position_usd": 200,
                "depth_unverified": True,
                "safety_report_hash": "hash_PASS",
                "symbol": "PASS",
                "token_class": "runner",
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
                "net_pnl_stop_pct": -8,
                "organic_score_label": "low",
                "pool": "pool_second_pass",
                "price_impact_bps": 12.0,
                "projected_fee_tvl_pct_day": 2.0,
                "quote_mint": USDC,
                "recommended_max_position_usd": 100,
                "safety_report_hash": "hash_SECOND",
                "symbol": "SECOND",
                "token_class": "narrative",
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
            usdc_rows = [row for row in doc["qualified"] if row["quote_mint"] == USDC]
            self.assertEqual(usdc_rows[0]["token_class"], "narrative")
            self.assertEqual(usdc_rows[0]["net_pnl_stop_pct"], -8)
            self.assertEqual(usdc_rows[0]["recommended_max_position_usd"], 100)
            self.assertEqual(usdc_rows[0]["organic_score_label"], "low")
            rec_rows = [json.loads(line) for line in recs.read_text().splitlines()]
            self.assertEqual(len(rec_rows), 2)
            self.assertEqual(rec_rows[1]["status"], "active")
            self.assertEqual(rec_rows[1]["recommended_action"], "consider_enter")
            self.assertEqual(rec_rows[1]["pool"], "pool_second_pass")
            self.assertEqual(rec_rows[1]["quote_mint"], USDC)
            self.assertEqual(rec_rows[1]["token_class"], "narrative")
            self.assertEqual(rec_rows[1]["net_pnl_stop_pct"], -8)
            self.assertEqual(rec_rows[1]["recommended_max_position_usd"], 100)
            self.assertEqual(rec_rows[1]["organic_score_label"], "low")
            self.assertIsInstance(rec_rows[1]["expires_at_ms"], int)
            archive_rows = [json.loads(line) for line in archive.read_text().splitlines()]
            self.assertEqual(len(archive_rows), 2)
            self.assertEqual(archive_rows[0]["qualified"][1]["token_class"], "narrative")
            self.assertEqual(archive_rows[0]["qualified"][1]["net_pnl_stop_pct"], -8)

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

    def test_defaults_match_scanner_intake_floor(self):
        self.assertEqual(ms.DEFAULT_MIN_AGE_HOURS, 24)
        self.assertEqual(ms.DEFAULT_MIN_MCAP_USD, 5_000_000)


if __name__ == "__main__":
    unittest.main()
