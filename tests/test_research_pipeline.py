import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import scripts.research_scout as scout
import scripts.feature_lab as lab


class ResearchPipelineTests(unittest.TestCase):
    def setUp(self):
        self.old_scout_root = scout.ROOT
        self.old_lab_root = lab.ROOT
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        scout.ROOT = root
        lab.ROOT = root
        for name in ("config", "research", "history", "logs"):
            (root / name).mkdir()
        (root / "config/feature_registry.json").write_text(json.dumps({"schema_version": 1, "promoted_features": []}))

    def tearDown(self):
        scout.ROOT = self.old_scout_root
        lab.ROOT = self.old_lab_root
        self.temp.cleanup()

    def test_research_scout_appends_structured_local_candidates(self):
        source = self.old_scout_root / "research/test_seed.md"
        local = scout.ROOT / "research/local_seed.md"
        local.write_text("# Seed\nidea: Fee velocity spikes after compression may predict LP fee opportunity.\n")
        (scout.ROOT / "research/sources.json").write_text(json.dumps({"sources": [{"id": "local", "path": "research/local_seed.md", "tags": ["fees"]}]}))

        result = scout.run_once()

        self.assertTrue(result["ok"])
        self.assertEqual(result["appended"], 1)
        rows = [json.loads(line) for line in (scout.ROOT / "research/candidates.jsonl").read_text().splitlines()]
        self.assertEqual(rows[0]["source_id"], "local")
        self.assertEqual(rows[0]["status"], "candidate")
        self.assertIn("hypothesis", rows[0])
        self.assertNotIn("PRIVATE_KEY", json.dumps(rows[0]))

    def test_research_scout_skips_network_sources_by_default(self):
        (scout.ROOT / "research/sources.json").write_text(json.dumps({"sources": [{"id": "web", "url": "https://example.com/research", "tags": ["external"]}]}))

        result = scout.run_once()

        self.assertTrue(result["ok"])
        self.assertEqual(result["appended"], 0)
        self.assertEqual(result["skipped_network"], 1)

    def test_research_scout_allow_network_extracts_curated_url_candidates(self):
        (scout.ROOT / "research/sources.json").write_text(json.dumps({"sources": [{"id": "web", "url": "https://example.com/research", "tags": ["fees", "volatility"]}]}))
        html = b"""
        <html><head><meta name='description' content='Fee APR improves when liquidity depth expands.'></head>
        <body><h2>Volatility compression range strategy</h2>
        <p>hypothesis: PRIVATE_KEY material in source text should be redacted while fee velocity remains useful.</p></body></html>
        """
        class Response:
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def read(self, limit): return html[:limit]
        with mock.patch.object(scout.urllib.request, 'urlopen', return_value=Response()):
            result = scout.run_once(allow_network=True)

        self.assertTrue(result["ok"])
        self.assertGreaterEqual(result["appended"], 2)
        self.assertEqual(result["network_errors"], 0)
        rows = [json.loads(line) for line in (scout.ROOT / "research/candidates.jsonl").read_text().splitlines()]
        self.assertTrue(all(row["evidence"]["network_used"] for row in rows))
        payload = json.dumps(rows)
        self.assertNotIn("https://example.com", payload)
        self.assertNotIn("PRIVATE_KEY", payload)
        self.assertIn("[redacted-key-name]", payload)

    def test_research_scout_allow_network_errors_fail_closed(self):
        (scout.ROOT / "research/sources.json").write_text(json.dumps({"sources": [{"id": "web", "url": "https://example.com/research", "tags": ["fees"]}]}))
        with mock.patch.object(scout.urllib.request, 'urlopen', side_effect=OSError("network down")):
            result = scout.run_once(allow_network=True)

        self.assertTrue(result["ok"])
        self.assertEqual(result["appended"], 0)
        self.assertEqual(result["network_errors"], 1)
        self.assertEqual(result["status"], "network_errors")
        self.assertFalse((scout.ROOT / "research/candidates.jsonl").exists())

    def test_feature_lab_fails_safe_when_history_is_insufficient(self):
        (lab.ROOT / "research/candidates.jsonl").write_text(json.dumps({"id": "C1", "hypothesis": "x", "feature_family": "fee_velocity", "status": "candidate"}) + "\n")

        result = lab.run_once(min_snapshots=3)

        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], "insufficient_data")
        out = json.loads((lab.ROOT / "research/experiments/latest_feature_lab.json").read_text())
        self.assertEqual(out["status"], "insufficient_data")
        self.assertIn("need at least", out["reason"])

    def _write_split_history(self, n=120):
        """First half: high fee velocity with rsi<60; second half: low fee velocity with rsi>60.
        A predicate selecting the first half has real positive lift on forward fee opportunity."""
        rows = []
        for i in range(n):
            hot = i < n // 2
            packet = {"ts_ms": 1000000 + i * 300000, "derived": {
                "market": {"price_returns_bps": {"5m": 10.0}, "rsi": {"current": 50.0 if hot else 70.0}},
                "fee_generation": {"fee_velocity_usd_per_hour": 1000.0 if hot else 10.0},
            }}
            rows.append({"packet": packet, "wake": {"wakeAgent": False}})
        (lab.ROOT / "history/market_snapshots.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n")

    def test_feature_lab_evaluates_candidates_and_promotes_without_approval(self):
        candidate = {"id": "C1", "hypothesis": "Low RSI regime here coincides with high fee velocity and predicts opportunity",
                     "feature_family": "fee_velocity", "status": "candidate",
                     "predicate": {"field": "rsi", "op": "<", "value": 60}}
        (lab.ROOT / "research/candidates.jsonl").write_text(json.dumps(candidate) + "\n")
        self._write_split_history()

        result = lab.run_once(min_snapshots=3)

        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], "evaluated")
        self.assertEqual(result["experiments"][0]["promotion_decision"], "promoted")
        registry = json.loads((lab.ROOT / "config/feature_registry.json").read_text())
        self.assertEqual(registry["promoted_features"][0]["candidate_id"], "C1")
        self.assertEqual(registry["promoted_features"][0]["evaluation"]["outcome_basis"], "pool_fee_opportunity")

    def test_feature_lab_does_not_promote_sdk_table_or_market_context_snippets(self):
        candidates = [
            {"id": "SDK1", "hypothesis": "Add liquidity to existing position", "feature_family": "market_context", "status": "candidate"},
            {"id": "SDK2", "hypothesis": "| `create` | Given the DLMM address, create an instance to access the state and functions | `Promise ` |", "feature_family": "market_context", "status": "candidate"},
            {"id": "SDK3", "hypothesis": "| `createMultiple` | Given a list of DLMM addresses, create instances to access the state and functions | `Promise >` |", "feature_family": "market_context", "status": "candidate"},
            {"id": "OK1", "hypothesis": "Fee velocity acceleration after volatility compression predicts LP fee opportunity",
             "feature_family": "fee_velocity", "status": "candidate",
             "predicate": {"field": "rsi", "op": "<", "value": 60}},
        ]
        (lab.ROOT / "research/candidates.jsonl").write_text("\n".join(json.dumps(row) for row in candidates) + "\n")
        self._write_split_history()

        result = lab.run_once(min_snapshots=3)

        decisions = {row["candidate_id"]: row["promotion_decision"] for row in result["experiments"]}
        self.assertEqual(decisions["SDK1"], "not_testable")
        self.assertEqual(decisions["SDK2"], "not_testable")
        self.assertEqual(decisions["SDK3"], "not_testable")
        self.assertEqual(decisions["OK1"], "promoted")
        registry = json.loads((lab.ROOT / "config/feature_registry.json").read_text())
        self.assertEqual([row["candidate_id"] for row in registry["promoted_features"]], ["OK1"])

    def test_feature_lab_prunes_existing_bad_promoted_features(self):
        registry = {
            "schema_version": 1,
            "promotion_policy": {"min_score": 0.1, "min_snapshots": 3},
            "promoted_features": [
                {"candidate_id": "BAD1", "hypothesis": "Add liquidity to existing position", "feature_family": "market_context", "score": 0.5},
                {"candidate_id": "BAD2", "hypothesis": "| `create` | Given the DLMM address, create an instance to access the state and functions | `Promise ` |", "feature_family": "market_context", "score": 0.5},
                {"candidate_id": "GOOD", "hypothesis": "RSI divergence predicts directional breakout risk",
                 "feature_family": "indicator_context", "score": 0.5,
                 "predicate": {"field": "rsi_slope", "op": "<", "value": 0}},
            ],
        }
        (lab.ROOT / "config/feature_registry.json").write_text(json.dumps(registry))
        (lab.ROOT / "research/candidates.jsonl").write_text("")
        rows = []
        for i in range(4):
            packet = {"ts_ms": 1000 + i, "derived": {"market": {"price_returns_bps": {"5m": 20 + i}}, "fee_generation": {"fee_velocity_usd_per_hour": 1.0}}}
            rows.append({"packet": packet, "wake": {"wakeAgent": True}})
        (lab.ROOT / "history/market_snapshots.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n")

        result = lab.run_once(min_snapshots=3)

        self.assertEqual(result["pruned_promoted_count"], 2)
        updated = json.loads((lab.ROOT / "config/feature_registry.json").read_text())
        self.assertEqual([row["candidate_id"] for row in updated["promoted_features"]], ["GOOD"])

    def test_feature_lab_negative_lift_scores_zero(self):
        # A predicate that selects the WORSE regime must score 0, never negative.
        feats = [{"rsi": 50.0}] * 30 + [{"rsi": 70.0}] * 30
        outcomes = [1.0] * 30 + [100.0] * 30
        score, detail = lab.score_candidate_predicate(
            {"predicate": {"field": "rsi", "op": "<", "value": 60}}, feats, outcomes)
        self.assertEqual(score, 0.0)
        self.assertLess(detail["lift"], 0)


if __name__ == "__main__":
    unittest.main()
