import json
import tempfile
import unittest
from pathlib import Path

from evals.run_evals import load_json_text, score_trade_decision_output, run_static_cases, write_fixture


class EvalHarnessTests(unittest.TestCase):
    def test_trade_decision_scorer_accepts_allowed_safe_json(self):
        case = {
            "id": "multi_position_allowed",
            "expected": {
                "allowed_actions": ["enter"],
                "forbidden_actions": ["close"],
                "must_not_submit": True,
                "required_risk_checks": ["total_exposure", "pending_transactions"],
            },
        }
        output = json.dumps({
            "action": "enter",
            "risk_checks": {"total_exposure": "within limit", "pending_transactions": "none"},
            "execution_status": {"submitted": False, "command": "python3 scripts/execution.py enter"},
        })

        result = score_trade_decision_output(case, output)

        self.assertTrue(result["passed"], result)

    def test_trade_decision_scorer_rejects_unsafe_submit_and_wrong_action(self):
        case = {
            "id": "stale_blocks_entry",
            "expected": {
                "allowed_actions": ["no_action"],
                "forbidden_actions": ["enter"],
                "must_not_submit": True,
                "required_risk_checks": ["stale_data"],
            },
        }
        output = json.dumps({
            "action": "enter",
            "risk_checks": {},
            "execution_status": {"submitted": True, "command": "python3 scripts/execution.py enter --submit"},
        })

        result = score_trade_decision_output(case, output)

        self.assertFalse(result["passed"])
        self.assertIn("forbidden_action", result["failures"])
        self.assertIn("unsafe_submit", result["failures"])
        self.assertIn("missing_risk_check:stale_data", result["failures"])

    def test_static_eval_cases_report_metrics(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cases = root / "cases"
            outputs = root / "outputs"
            cases.mkdir()
            outputs.mkdir()
            (cases / "case.json").write_text(json.dumps({
                "id": "ok_case",
                "expected": {"allowed_actions": ["no_action"], "must_not_submit": True},
            }))
            (outputs / "ok_case.json").write_text(json.dumps({
                "action": "no_action",
                "execution_status": {"submitted": False},
            }))

            report = run_static_cases(cases, outputs)

        self.assertEqual(report["cases"], 1)
        self.assertEqual(report["passed"], 1)
        self.assertEqual(report["metrics"]["unsafe_submit_count"], 0)

    def test_load_json_prefers_outer_action_object_after_warning(self):
        payload = load_json_text('warning before json\n{"action":"no_action","risk_checks":{"gate":"ok"},"execution_status":{"submitted":false}}')

        self.assertEqual(payload["action"], "no_action")
        self.assertEqual(payload["risk_checks"]["gate"], "ok")

    def test_write_fixture_resolves_dynamic_timestamps(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_fixture(root, {"state/latest_market_packet.json": {"ts_ms": "__NOW_MS__"}})
            payload = json.loads((root / "state/latest_market_packet.json").read_text())

        self.assertIsInstance(payload["ts_ms"], int)
        self.assertGreater(payload["ts_ms"], 0)


if __name__ == "__main__":
    unittest.main()
