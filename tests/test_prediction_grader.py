"""Tests for scripts/grade_predictions.py."""
import json
import unittest
import tempfile
from pathlib import Path

import scripts.grade_predictions as gp


def feature_row(ts_ms, position, claimable, x_ui=0.0, y_ui=250.0):
    return {
        'ts_ms': ts_ms,
        'derived': {
            'positions': [{
                'position': position, 'pool': 'POOL1', 'value_usd': 250.0,
                'claimable_fee_usd': claimable, 'tokenX_ui': x_ui, 'tokenY_ui': y_ui,
            }],
        },
    }


def decision(ts_ms, position, prediction_check=None, prediction='position fee velocity >= $0.5/h within 6h'):
    row = {
        'ts_ms': ts_ms,
        'action': 'enter',
        'position': position,
        'pool': 'POOL1',
        'strategy_id': 'momentum_fee_lp',
        'prediction': prediction,
    }
    if prediction_check is not None:
        row['prediction_check'] = prediction_check
    return row


class PredictionGraderTests(unittest.TestCase):
    hour = 3600 * 1000

    def run_grade(self, td, decisions, features, ledger=None, now_ms=None):
        (td / 'logs').mkdir(parents=True, exist_ok=True)
        (td / 'history').mkdir(parents=True, exist_ok=True)
        (td / 'logs' / 'decisions.jsonl').write_text(''.join(json.dumps(d) + '\n' for d in decisions))
        (td / 'logs' / 'executions.jsonl').write_text('')
        (td / 'history' / 'features.jsonl').write_text(''.join(json.dumps(f) + '\n' for f in features))
        ledger_path = td / 'history' / 'position_ledger.jsonl'
        ledger_path.write_text(''.join(json.dumps(r) + '\n' for r in (ledger or [])))
        grades_path = td / 'history' / 'prediction_grades.jsonl'
        now_ms = now_ms if now_ms is not None else 500_000_000
        return gp.grade_all(
            td / 'logs' / 'decisions.jsonl',
            td / 'logs' / 'executions.jsonl',
            td / 'history' / 'features.jsonl',
            ledger_path,
            grades_path,
            now_ms=now_ms,
        ), grades_path

    def read_grades(self, path):
        return list(gp.iter_jsonl(path))

    def test_hit_from_features(self):
        entry = 1_000_000
        check = {'metric': 'position_fee_velocity_usd_per_hour', 'op': '>=', 'value': 0.5, 'horizon_hours': 6}
        features = [
            feature_row(entry, 'A', 0.0),
            feature_row(entry + 6 * self.hour, 'A', 3.0),
        ]
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _, grades_path = self.run_grade(td, [decision(entry, 'A', check)], features)
            rows = self.read_grades(grades_path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['verdict'], 'hit')
            self.assertEqual(rows[0]['basis'], 'features')
            self.assertAlmostEqual(rows[0]['realized_value'], 0.5)

    def test_miss_from_features(self):
        entry = 1_000_000
        check = {'metric': 'position_fee_velocity_usd_per_hour', 'op': '>=', 'value': 1.0, 'horizon_hours': 6}
        features = [
            feature_row(entry, 'A', 0.0),
            feature_row(entry + 6 * self.hour, 'A', 1.0),
        ]
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _, grades_path = self.run_grade(td, [decision(entry, 'A', check)], features)
            rows = self.read_grades(grades_path)
            self.assertEqual(rows[0]['verdict'], 'miss')
            self.assertAlmostEqual(rows[0]['realized_value'], 1.0 / 6.0, places=4)

    def test_fallback_to_ledger_on_claim_reset(self):
        entry = 1_000_000
        check = {'metric': 'position_fee_velocity_usd_per_hour', 'op': '>=', 'value': 0.5, 'horizon_hours': 6}
        features = [
            feature_row(entry, 'A', 0.0),
            feature_row(entry + 2 * self.hour, 'A', 2.0),
            feature_row(entry + 4 * self.hour, 'A', 0.1),
            feature_row(entry + 6 * self.hour, 'A', 1.1),
        ]
        ledger = [{
            'position': 'A', 'pool': 'POOL1', 'fees_observed_usd': 3.0, 'lifetime_hours': 6.0,
            'first_seen_ms': entry, 'last_seen_ms': entry + 6 * self.hour, 'status': 'closed',
        }]
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _, grades_path = self.run_grade(td, [decision(entry, 'A', check)], features, ledger=ledger)
            rows = self.read_grades(grades_path)
            self.assertEqual(rows[0]['basis'], 'ledger')
            self.assertEqual(rows[0]['verdict'], 'hit')
            self.assertAlmostEqual(rows[0]['realized_value'], 0.5)

    def test_ungradeable_freetext(self):
        entry = 1_000_000
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _, grades_path = self.run_grade(
                td,
                [decision(entry, 'A', prediction_check=None)],
                [feature_row(entry, 'A', 0.0)],
            )
            rows = self.read_grades(grades_path)
            self.assertEqual(rows[0]['verdict'], 'ungradeable_freetext')
            self.assertEqual(rows[0]['basis'], 'none')

    def test_idempotent(self):
        entry = 1_000_000
        check = {'metric': 'position_fee_velocity_usd_per_hour', 'op': '>=', 'value': 0.5, 'horizon_hours': 6}
        features = [feature_row(entry, 'A', 0.0), feature_row(entry + 6 * self.hour, 'A', 3.0)]
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            first, grades_path = self.run_grade(td, [decision(entry, 'A', check)], features)
            second, _ = self.run_grade(td, [decision(entry, 'A', check)], features)
            self.assertEqual(first[1]['graded_total'], 1)
            self.assertEqual(second[1]['graded_total'], 0)
            self.assertEqual(len(self.read_grades(grades_path)), 1)

    def test_early_close_uses_ledger_basis(self):
        entry = 1_000_000
        check = {'metric': 'position_fee_velocity_usd_per_hour', 'op': '>=', 'value': 0.5, 'horizon_hours': 6}
        features = [
            feature_row(entry, 'A', 0.0),
            feature_row(entry + 2 * self.hour, 'A', 2.0),
        ]
        ledger = [{
            'position': 'A', 'pool': 'POOL1', 'fees_observed_usd': 2.0, 'lifetime_hours': 2.0,
            'first_seen_ms': entry, 'last_seen_ms': entry + 2 * self.hour, 'status': 'closed',
        }]
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _, grades_path = self.run_grade(td, [decision(entry, 'A', check)], features, ledger=ledger)
            rows = self.read_grades(grades_path)
            self.assertEqual(rows[0]['basis'], 'ledger')
            self.assertAlmostEqual(rows[0]['realized_value'], 1.0)
            self.assertEqual(rows[0]['verdict'], 'hit')

    def test_deadline_not_passed_skips(self):
        entry = 9_000_000
        check = {'metric': 'position_fee_velocity_usd_per_hour', 'op': '>=', 'value': 0.5, 'horizon_hours': 72}
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            _, grades_path = self.run_grade(
                td, [decision(entry, 'A', check)], [feature_row(entry, 'A', 0.0)], now_ms=entry + self.hour,
            )
            self.assertEqual(len(self.read_grades(grades_path)), 0)


if __name__ == '__main__':
    unittest.main()
