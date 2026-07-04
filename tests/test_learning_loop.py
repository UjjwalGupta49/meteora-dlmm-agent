"""Tests for the self-learning loop: position ledger, equity mark, strategy
scorecard, and predicate-based feature lab scoring."""
import json
import unittest
import tempfile
from pathlib import Path

import scripts.position_ledger as pl
import scripts.equity_mark as em
import scripts.strategy_scorecard as sc
import scripts.feature_lab as fl


def snapshot(ts_ms, positions, fee_velocity=500.0, ret_5m=10.0, rsi=50.0, position_fee_velocity=0.0):
    return {
        "packet": {
            "ts_ms": ts_ms,
            "derived": {
                "hype_price_usd": 60.0,
                "wallet": {"usdc_balance": 100.0, "hype_balance": 1.0, "sol_balance": 0.5},
                "market": {
                    "price_returns_bps": {"5m": ret_5m, "15m": 0, "1h": 0},
                    "rsi": {"current": rsi, "slope": 0.1},
                    "macd": {"histogram_delta": 0.01},
                    "volume_growth_ratio": 1.0,
                },
                "fee_generation": {
                    "fee_velocity_usd_per_hour": fee_velocity,
                    "fee_velocity_change_pct": 0.0,
                    "position_fee_velocity_usd_per_hour": position_fee_velocity,
                },
                "price_source_disagreement_bps": 2.0,
                "positions": positions,
            },
        },
        "wake": {"wakeAgent": False},
    }


def position(key, value=250.0, claimable=0.0, active=True, econ_oor=False, x_ui=0.0, y_ui=250.0):
    return {
        "position": key, "pool": "POOL1", "value_usd": value,
        "claimable_fee_usd": claimable, "activeBinHasPositionLiquidity": active,
        "economically_out_of_range": econ_oor, "tokenX_ui": x_ui, "tokenY_ui": y_ui,
        "lowerBinId": -100, "upperBinId": -40,
    }


class PositionLedgerTests(unittest.TestCase):
    def test_ledger_lifecycle_and_side(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            hour = 3600 * 1000
            snaps = []
            # Position A: one-sided USDC, present 3 snapshots then closed.
            for i in range(3):
                claimable = 0.5 * i
                snaps.append(snapshot(1000000 + i * hour, [position("A", claimable=claimable, active=(i < 2), econ_oor=(i == 2))]))
            # Final snapshot: A gone (closed), B open two-sided.
            snaps.append(snapshot(1000000 + 3 * hour, [position("B", x_ui=2.0, y_ui=125.0)]))
            hist = td / "history.jsonl"
            hist.write_text("".join(json.dumps(s) + "\n" for s in snaps))
            (td / "executions.jsonl").write_text("")
            (td / "decisions.jsonl").write_text("")
            ledger, latest_ts = pl.build_ledger(hist, td / "executions.jsonl", td / "decisions.jsonl")
            self.assertEqual(len(ledger), 2)
            a = next(r for r in ledger if r["position"] == "A")
            b = next(r for r in ledger if r["position"] == "B")
            self.assertEqual(a["status"], "closed")
            self.assertEqual(b["status"], "open")
            self.assertEqual(a["side_at_entry"], "one_sided_usdc")
            self.assertEqual(b["side_at_entry"], "two_sided")
            self.assertAlmostEqual(a["fees_observed_usd"], 1.0)  # 0 -> 0.5 -> 1.0
            self.assertAlmostEqual(a["active_time_pct"], 66.67, places=1)
            self.assertAlmostEqual(a["econ_oor_time_pct"], 33.33, places=1)
            self.assertEqual(a["bin_width"], 61)

    def test_fees_survive_claim_reset(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            hour = 3600 * 1000
            claims = [0.0, 2.0, 0.1, 1.1]  # claim happens between 2.0 and 0.1
            snaps = [snapshot(1000000 + i * hour, [position("A", claimable=c)]) for i, c in enumerate(claims)]
            hist = td / "h.jsonl"
            hist.write_text("".join(json.dumps(s) + "\n" for s in snaps))
            (td / "e.jsonl").write_text("")
            (td / "d.jsonl").write_text("")
            ledger, _ = pl.build_ledger(hist, td / "e.jsonl", td / "d.jsonl")
            self.assertAlmostEqual(ledger[0]["fees_observed_usd"], 3.0)  # +2.0 and +1.0

    def test_pnl_vs_hold_negative_when_il_dominates(self):
        """Two-sided entry, price rises: LP loses vs simply holding entry mix."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            hour = 3600 * 1000
            # Entry: 2 HYPE + 100 USDC, value 250 -> implied price 75.
            snaps = [snapshot(1000000, [position("A", value=250.0, x_ui=2.0, y_ui=100.0, claimable=0.0)])]
            # Price rises to 90; LP rebalances to 1.2 HYPE + 142 USDC, value still 250.
            snaps.append(snapshot(1000000 + hour, [position("A", value=250.0, x_ui=1.2, y_ui=142.0, claimable=0.5)]))
            # Position closed (absent from final snapshot).
            snaps.append(snapshot(1000000 + 2 * hour, []))
            hist = td / "h.jsonl"
            hist.write_text("".join(json.dumps(s) + "\n" for s in snaps))
            (td / "e.jsonl").write_text("")
            (td / "d.jsonl").write_text("")
            ledger, _ = pl.build_ledger(hist, td / "e.jsonl", td / "d.jsonl")
            row = ledger[0]
            # hold = 2*90 + 100 = 280; pnl_vs_hold = (250 + 0.5) - 280 = -29.5
            self.assertEqual(row["status"], "closed")
            self.assertAlmostEqual(row["pnl_vs_hold_at_entry_usd"], -29.5)
            self.assertGreater(row["realized_pnl_estimate_usd"], 0)

    def test_pnl_vs_hold_all_usdc_entry(self):
        """All-USDC entry needs no price; hold value is entry USDC."""
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            hour = 3600 * 1000
            snaps = [snapshot(1000000, [position("A", value=250.0, x_ui=0.0, y_ui=250.0, claimable=0.0)])]
            snaps.append(snapshot(1000000 + hour, [position("A", value=248.0, x_ui=0.0, y_ui=248.0, claimable=1.0)]))
            snaps.append(snapshot(1000000 + 2 * hour, []))
            hist = td / "h.jsonl"
            hist.write_text("".join(json.dumps(s) + "\n" for s in snaps))
            (td / "e.jsonl").write_text("")
            (td / "d.jsonl").write_text("")
            ledger, _ = pl.build_ledger(hist, td / "e.jsonl", td / "d.jsonl")
            row = ledger[0]
            # hold = 250; pnl_vs_hold = (248 + 1) - 250 = -1.0
            self.assertAlmostEqual(row["pnl_vs_hold_at_entry_usd"], -1.0)

    def test_pnl_vs_hold_none_when_entry_tokens_missing(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            hour = 3600 * 1000
            legacy_pos = {
                "position": "A", "pool": "POOL1", "value_usd": 250.0,
                "claimable_fee_usd": 0.0, "activeBinHasPositionLiquidity": True,
                "economically_out_of_range": False,
                "lowerBinId": -100, "upperBinId": -40,
            }
            snaps = [snapshot(1000000, [legacy_pos])]
            snaps.append(snapshot(1000000 + hour, []))
            hist = td / "h.jsonl"
            hist.write_text("".join(json.dumps(s) + "\n" for s in snaps))
            (td / "e.jsonl").write_text("")
            (td / "d.jsonl").write_text("")
            ledger, _ = pl.build_ledger(hist, td / "e.jsonl", td / "d.jsonl")
            self.assertIsNone(ledger[0]["entry_token_x_ui"])
            self.assertIsNone(ledger[0]["entry_token_y_ui"])
            self.assertIsNone(ledger[0]["pnl_vs_hold_at_entry_usd"])


class EquityMarkTests(unittest.TestCase):
    def test_mark_and_benchmarks(self):
        pkt = snapshot(5000, [position("A", value=250.0, claimable=5.0)])["packet"]
        mark = em.compute_mark(pkt)
        # 100 usdc + 1 hype * 60 + 250 position + 5 claimable
        self.assertAlmostEqual(mark["total_usd"], 415.0)
        baseline = {"total_usd": 400.0, "hype_price_usd": 50.0}
        row = em.with_benchmarks(mark, baseline)
        self.assertAlmostEqual(row["bench_hold_usdc"], 400.0)
        self.assertAlmostEqual(row["bench_hold_5050"], 200.0 + 200.0 * 60.0 / 50.0)
        self.assertAlmostEqual(row["pnl_vs_usdc"], 15.0)

    def test_incomplete_packet_returns_none(self):
        self.assertIsNone(em.compute_mark({"ts_ms": 1, "derived": {}}))


class ScorecardTests(unittest.TestCase):
    def test_aggregate_and_coverage_note(self):
        rows = [
            {"side_at_entry": "one_sided_usdc", "status": "open", "entry_value_usd": 250,
             "fees_observed_usd": 1.0, "fee_yield_pct_per_day": 0.2, "active_time_pct": 40.0,
             "econ_oor_time_pct": 50.0, "strategy_id": "low_criteria_probe_lp"},
            {"side_at_entry": "one_sided_usdc", "status": "closed", "entry_value_usd": 250,
             "fees_observed_usd": 2.0, "fee_yield_pct_per_day": 0.4, "active_time_pct": 60.0,
             "econ_oor_time_pct": 20.0, "realized_pnl_estimate_usd": 1.5, "strategy_id": None},
            {"side_at_entry": "one_sided_usdc", "status": "open", "entry_value_usd": 100,
             "fees_observed_usd": 0.5, "fee_yield_pct_per_day": 0.1, "active_time_pct": 20.0,
             "econ_oor_time_pct": 70.0, "strategy_id": None},
        ]
        by_side = sc.aggregate(rows, "side_at_entry")
        self.assertEqual(by_side["one_sided_usdc"]["n"], 3)
        self.assertAlmostEqual(by_side["one_sided_usdc"]["deployed_usd"], 600.0)
        notes = sc.evidence_notes(by_side, None)
        self.assertTrue(any("no two_sided positions" in n for n in notes))

    def test_aggregate_pnl_vs_hold(self):
        rows = [
            {"side_at_entry": "two_sided", "status": "closed", "entry_value_usd": 250,
             "fees_observed_usd": 1.0, "fee_yield_pct_per_day": 0.2, "active_time_pct": 40.0,
             "econ_oor_time_pct": 50.0, "pnl_vs_hold_at_entry_usd": -10.0, "strategy_id": "a"},
            {"side_at_entry": "two_sided", "status": "closed", "entry_value_usd": 250,
             "fees_observed_usd": 2.0, "fee_yield_pct_per_day": 0.4, "active_time_pct": 60.0,
             "econ_oor_time_pct": 20.0, "realized_pnl_estimate_usd": 1.5, "pnl_vs_hold_at_entry_usd": -5.0,
             "strategy_id": "a"},
            {"side_at_entry": "one_sided_usdc", "status": "open", "entry_value_usd": 100,
             "fees_observed_usd": 0.5, "fee_yield_pct_per_day": 0.1, "active_time_pct": 20.0,
             "econ_oor_time_pct": 70.0, "strategy_id": None},
        ]
        by_side = sc.aggregate(rows, "side_at_entry")
        self.assertAlmostEqual(by_side["two_sided"]["pnl_vs_hold_at_entry_usd"], -15.0)
        self.assertIsNone(by_side["one_sided_usdc"]["pnl_vs_hold_at_entry_usd"])


class FeatureLabPredicateTests(unittest.TestCase):
    def make_history(self, n=120):
        """First half: high fee velocity + rsi<60; second half: low fee velocity + rsi>60."""
        hour = 300 * 1000
        snaps = []
        for i in range(n):
            hot = i < n // 2
            snaps.append(snapshot(1000000 + i * hour, [], fee_velocity=1000.0 if hot else 10.0,
                                  rsi=50.0 if hot else 70.0))
        return snaps

    def test_predicate_split_scores_lift(self):
        snaps = self.make_history()
        packets = fl.valid_snapshots(snaps)
        feats, outcomes = fl.forward_outcomes(packets)
        good = {"predicate": {"field": "rsi", "op": "<", "value": 60}}
        score, detail = fl.score_candidate_predicate(good, feats, outcomes)
        self.assertGreater(score, 0.1, detail)
        self.assertGreaterEqual(detail["n_true"], 25)
        self.assertGreaterEqual(detail["n_false"], 25)
        self.assertEqual(detail["outcome_basis"], "pool_fee_opportunity")

    def test_deployed_book_scores_position_fee_velocity_over_pool_opportunity(self):
        hour = 300 * 1000
        snaps = []
        for i in range(140):
            pool_hot = i < 70
            snaps.append(snapshot(1000000 + i * hour, [position("LP")],
                                  fee_velocity=1000.0 if pool_hot else 10.0,
                                  position_fee_velocity=10.0 if pool_hot else 1000.0,
                                  rsi=50.0 if pool_hot else 70.0))
        packets = fl.valid_snapshots(snaps)
        feats, outcomes = fl.forward_outcomes(packets)
        pool_candidate = {"predicate": {"field": "rsi", "op": "<", "value": 60}}
        position_candidate = {"predicate": {"field": "rsi", "op": ">", "value": 60}}

        pool_score, pool_detail = fl.score_candidate_predicate(pool_candidate, feats, outcomes)
        position_score, position_detail = fl.score_candidate_predicate(position_candidate, feats, outcomes)

        self.assertGreater(position_score, pool_score)
        self.assertGreater(position_score, 0.1, position_detail)
        self.assertEqual(pool_score, 0.0)
        self.assertEqual(position_detail["outcome_basis"], "position_fee_velocity")
        self.assertEqual(pool_detail["outcome_basis"], "position_fee_velocity")

    def test_useless_predicate_scores_zero(self):
        snaps = self.make_history()
        packets = fl.valid_snapshots(snaps)
        feats, outcomes = fl.forward_outcomes(packets)
        # rsi > 60 selects the LOW fee-velocity half: negative lift -> 0.
        bad = {"predicate": {"field": "rsi", "op": ">", "value": 60}}
        score, _ = fl.score_candidate_predicate(bad, feats, outcomes)
        self.assertEqual(score, 0.0)

    def test_missing_predicate_not_testable(self):
        c = {"feature_family": "fee_velocity", "status": "candidate",
             "hypothesis": "Fee velocity acceleration may identify fee-rich ranges."}
        self.assertFalse(fl.is_testable_candidate(c))

    def test_readme_scrape_not_testable(self):
        c = {"feature_family": "market_context", "status": "candidate",
             "hypothesis": "| `getAllPresetParameters` | Get all the preset params | `Promise ` |"}
        self.assertFalse(fl.is_testable_candidate(c))

    def test_insufficient_split_no_promotion(self):
        snaps = self.make_history(n=40)  # too small for MIN_GROUP on both sides after forward window
        packets = fl.valid_snapshots(snaps)
        feats, outcomes = fl.forward_outcomes(packets)
        pred = {"predicate": {"field": "rsi", "op": "<", "value": 60}}
        score, detail = fl.score_candidate_predicate(pred, feats, outcomes)
        self.assertEqual(score, 0.0)
        self.assertTrue(detail.get("insufficient_split"))

    def test_compound_predicate(self):
        feats = {"rsi": 50.0, "fee_velocity_usd_per_hour": 700.0}
        pred = {"all": [{"field": "rsi", "op": "<", "value": 60},
                        {"field": "fee_velocity_usd_per_hour", "op": ">", "value": 500}]}
        self.assertTrue(fl.eval_predicate(pred, feats))
        self.assertTrue(fl.predicate_valid(pred))


if __name__ == "__main__":
    unittest.main()
