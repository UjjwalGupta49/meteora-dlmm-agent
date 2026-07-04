import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import scripts.posture as posture


HOUR_MS = 3_600_000
SMOOTHING = {
    "default_ceiling": 0.5,
    "max_raise_per_update": 0.15,
    "min_dwell_hours": 24,
    "raise_confirmations": 2,
}


def write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj))


def posture_doc(written_at=1_000, valid_until=100_000, regime="chop", ceiling=0.5, claims=None):
    return {
        "schema_version": 1,
        "written_at_ms": written_at,
        "valid_until_ms": valid_until,
        "regime": regime,
        "deployment_ceiling_fraction": ceiling,
        "inventory_bias": "neutral",
        "confidence": 0.7,
        "rationale": ["test"],
        "claims": claims if claims is not None else [],
        "evidence": {"coverage_days": 7, "return_30d_pct": 0.0},
    }


class PostureTests(unittest.TestCase):
    def test_load_and_validate_good_malformed_expired(self):
        good = posture_doc(claims=[{"metric": "return_7d_pct", "op": "<", "value": 0, "grade_at_ms": 2_000}])
        ok, errors = posture.validate(good, 1_500)
        self.assertTrue(ok, errors)

        with TemporaryDirectory() as td:
            bad = Path(td) / "bad.json"
            bad.write_text("{bad")
            self.assertIsNone(posture.load_raw(bad))
            ok, errors = posture.validate(posture.load_raw(bad), 1_500)
            self.assertFalse(ok)
            self.assertIn("raw_not_object", errors)

        ok, errors = posture.validate(posture_doc(valid_until=1_400), 1_500)
        self.assertFalse(ok)
        self.assertIn("expired", errors)

    def test_effective_cut_applies_immediately(self):
        with TemporaryDirectory() as td:
            path, state = Path(td) / "posture.json", Path(td) / "state.json"
            write_json(path, posture_doc(regime="bear", ceiling=0.15))
            view = posture.effective(path, state, 2_000, SMOOTHING)
            self.assertEqual(view["regime"], "bear")
            self.assertEqual(view["source"], "smoothed")
            self.assertAlmostEqual(view["ceiling"], 0.15)

    def test_effective_raise_needs_two_new_writes_and_caps(self):
        with TemporaryDirectory() as td:
            path, state = Path(td) / "posture.json", Path(td) / "state.json"
            write_json(path, posture_doc(written_at=1_000, regime="bear", ceiling=0.15))
            self.assertAlmostEqual(posture.effective(path, state, 2_000, SMOOTHING)["ceiling"], 0.15)

            write_json(path, posture_doc(written_at=2_000, regime="bear", ceiling=0.80))
            self.assertAlmostEqual(posture.effective(path, state, 3_000, SMOOTHING)["ceiling"], 0.15)
            self.assertAlmostEqual(posture.effective(path, state, 3_100, SMOOTHING)["ceiling"], 0.15)

            write_json(path, posture_doc(written_at=3_000, regime="bear", ceiling=0.80))
            self.assertAlmostEqual(posture.effective(path, state, 4_000, SMOOTHING)["ceiling"], 0.30)

    def test_effective_dwell_blocks_regime_flip_but_not_ceiling(self):
        with TemporaryDirectory() as td:
            path, state = Path(td) / "posture.json", Path(td) / "state.json"
            now = 100 * HOUR_MS
            write_json(state, {
                "schema_version": 1,
                "ceiling": 0.5,
                "regime": "bull",
                "last_flip_ms": now - HOUR_MS,
                "last_written_at_ms": 1,
                "candidate_streak": 0,
            })
            write_json(path, posture_doc(written_at=2, valid_until=now + 30 * HOUR_MS, regime="bear", ceiling=0.2))
            blocked = posture.effective(path, state, now, SMOOTHING)
            self.assertEqual(blocked["regime"], "bull")
            self.assertAlmostEqual(blocked["ceiling"], 0.2)

            flipped = posture.effective(path, state, now + 25 * HOUR_MS, SMOOTHING)
            self.assertEqual(flipped["regime"], "bear")

    def test_effective_defaults_on_stale(self):
        with TemporaryDirectory() as td:
            path, state = Path(td) / "posture.json", Path(td) / "state.json"
            write_json(path, posture_doc(valid_until=1_500, ceiling=0.1))
            self.assertEqual(
                posture.effective(path, state, 2_000, SMOOTHING),
                {"regime": "neutral", "ceiling": 0.5, "source": "default_stale"},
            )

    def test_grade_due_claims_once(self):
        with TemporaryDirectory() as td:
            path, grades = Path(td) / "posture.json", Path(td) / "grades.jsonl"
            claim = {"metric": "return_7d_pct", "op": "<", "value": 0, "grade_at_ms": 2_000}
            write_json(path, posture_doc(written_at=1_000, claims=[claim]))
            packet = {"derived": {"market": {"htf": {"return_7d_pct": -1.2}}}}

            first, summary = posture.grade_due_claims(path, packet, grades, 3_000)
            second, second_summary = posture.grade_due_claims(path, packet, grades, 3_000)

            self.assertEqual(summary["graded_total"], 1)
            self.assertEqual(first[0]["outcome"], "hit")
            self.assertEqual(second, [])
            self.assertEqual(second_summary["graded_total"], 0)
            self.assertEqual(len(grades.read_text().splitlines()), 1)

    def test_grade_due_claim_ungradable_when_htf_missing(self):
        with TemporaryDirectory() as td:
            path, grades = Path(td) / "posture.json", Path(td) / "grades.jsonl"
            claim = {"metric": "return_30d_pct", "op": ">", "value": 0, "grade_at_ms": 2_000}
            write_json(path, posture_doc(written_at=1_000, claims=[claim]))
            rows, _ = posture.grade_due_claims(path, {"derived": {"market": {"htf": {}}}}, grades, 3_000)
            self.assertEqual(rows[0]["outcome"], "ungradable")
            self.assertIsNone(rows[0]["realized_value"])


if __name__ == "__main__":
    unittest.main()
