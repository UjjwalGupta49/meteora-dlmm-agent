import json
import tempfile
import unittest
from pathlib import Path

import scripts.strategy_registry as sr


class StrategyRegistryTests(unittest.TestCase):
    def setUp(self):
        self.old_root = sr.ROOT
        self.temp = tempfile.TemporaryDirectory()
        sr.ROOT = Path(self.temp.name)
        (sr.ROOT / "config").mkdir()
        (sr.ROOT / "state").mkdir()
        (sr.ROOT / "research").mkdir()

    def tearDown(self):
        sr.ROOT = self.old_root
        self.temp.cleanup()

    def test_validate_registry_accepts_required_strategy_shape(self):
        registry = {
            "schema_version": 1,
            "strategies": [{
                "id": "mean_reversion_dip_lp",
                "enabled": True,
                "objective": "test",
                "thesis": "test",
                "entry_lens": "controlled_dip_with_stabilization",
                "positive_evidence": [],
                "negative_evidence": [],
                "sizing": {"default_max_usd": 50},
                "range_policy": {"style": "wide"},
            }],
        }
        self.assertEqual(sr.validate_registry(registry), [])

    def test_validate_registry_rejects_duplicate_and_missing_fields(self):
        registry = {"schema_version": 1, "strategies": [{"id": "x"}, {"id": "x"}]}
        errors = sr.validate_registry(registry)
        self.assertTrue(any("missing" in error for error in errors))
        self.assertIn("strategy_x_duplicate", errors)

    def test_active_recommendations_filters_expired_and_malformed(self):
        rows = [
            {"id":"old","status":"active","strategy_id":"s","recommended_action":"consider_enter","pair":"HYPE/USDC","pool":"P","confidence":0.5,"max_usd":50,"evidence":[],"risk_notes":[],"expires_at_ms":10},
            {"id":"bad","status":"active"},
            {"id":"ok","status":"active","strategy_id":"s","recommended_action":"consider_enter","pair":"HYPE/USDC","pool":"P","confidence":0.5,"max_usd":50,"evidence":[],"risk_notes":[],"expires_at_ms":999999},
        ]
        (sr.ROOT / "research/trade_recommendations.jsonl").write_text("\n".join(json.dumps(row) for row in rows) + "\n")
        self.assertEqual([row["id"] for row in sr.active_recommendations(now_ms=100)], ["ok"])

    def test_summary_includes_market_context_and_enabled_strategies(self):
        (sr.ROOT / "config/strategy_registry.json").write_text(json.dumps({"schema_version":1,"strategies":[{"id":"s","enabled":True,"objective":"o","thesis":"t","entry_lens":"e","positive_evidence":[],"negative_evidence":[],"sizing":{},"range_policy":{}}]}))
        packet = {"derived":{"base_price_usd":1,"market":{"price_returns_bps":{"5m":2},"rsi":{"current":40}},"positions":[],"pools":[{}],"price_source_disagreement_bps":1}}
        (sr.ROOT / "state/latest_market_packet.json").write_text(json.dumps(packet))
        out = sr.summary()
        self.assertEqual(out["enabled_strategies"], ["s"])
        self.assertEqual(out["market_context"]["base_price_usd"], 1)

    def test_live_registry_contains_low_criteria_learning_probe(self):
        registry = json.loads((self.old_root / "config/strategy_registry.json").read_text())
        strategies = {row.get("id"): row for row in registry.get("strategies", [])}
        probe = strategies.get("low_criteria_probe_lp")
        self.assertIsNotNone(probe)
        self.assertTrue(probe.get("enabled"))
        self.assertEqual(probe["sizing"]["default_max_usd"], 250)
        self.assertEqual(probe["entry_lens"], "learning_probe_when_flat_and_hard_gates_clean")
        self.assertIn("use_up_to_configured_250_per_position_cap", probe.get("behavior", []))


if __name__ == "__main__":
    unittest.main()

