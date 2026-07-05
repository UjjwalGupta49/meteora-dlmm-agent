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


def packet_doc(coverage_days=200, **overrides):
    htf = {
        "coverage_days": coverage_days,
        "return_7d_pct": 4.0,
        "return_30d_pct": 12.5,
        "price_vs_ma50_pct": 6.0,
        "price_vs_ma200_pct": 9.5,
        "ma50_slope_20d_pct": 2.0,
        "drawdown_from_90d_high_pct": -6.0,
        "realized_vol_30d_pct": 3.2,
    }
    htf.update(overrides)
    return {"derived": {"market": {"htf": htf}}}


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

    def test_effective_freezes_expired_posture_within_grace(self):
        with TemporaryDirectory() as td:
            path, state = Path(td) / "posture.json", Path(td) / "state.json"
            now = 100 * HOUR_MS
            write_json(path, posture_doc(valid_until=now - HOUR_MS, regime="bear", ceiling=0.7))
            write_json(state, {"schema_version": 1, "ceiling": 0.65, "regime": "bull"})
            view = posture.effective(path, state, now, SMOOTHING)
            self.assertEqual(view["regime"], "bull")
            self.assertEqual(view["source"], "stale_frozen")
            self.assertAlmostEqual(view["ceiling"], 0.65)

    def test_effective_decays_expired_posture_after_grace(self):
        with TemporaryDirectory() as td:
            path, state = Path(td) / "posture.json", Path(td) / "state.json"
            now = 100 * HOUR_MS
            valid_until = now - (posture.STALE_GRACE_HOURS + 12) * HOUR_MS
            write_json(path, posture_doc(valid_until=valid_until, regime="bull", ceiling=0.7))
            write_json(state, {"schema_version": 1, "ceiling": 0.8, "regime": "bull"})

            first = posture.effective(path, state, now, SMOOTHING)
            later = posture.effective(path, state, now + 6 * HOUR_MS, SMOOTHING)

            self.assertEqual(first["regime"], "bull")
            self.assertEqual(first["source"], "stale_decay")
            self.assertGreater(first["ceiling"], SMOOTHING["default_ceiling"])
            self.assertLess(first["ceiling"], 0.8)
            self.assertGreaterEqual(later["ceiling"], SMOOTHING["default_ceiling"])
            self.assertLess(later["ceiling"], first["ceiling"])

    def test_effective_defaults_on_missing_or_invalid_posture(self):
        with TemporaryDirectory() as td:
            path, state = Path(td) / "posture.json", Path(td) / "state.json"
            self.assertEqual(
                posture.effective(path, state, 2_000, SMOOTHING),
                {"regime": "neutral", "ceiling": 0.5, "source": "default_stale"},
            )
            write_json(path, posture_doc(valid_until=1_500, regime="invalid", ceiling=0.1))
            self.assertEqual(
                posture.effective(path, state, 2_000, SMOOTHING),
                {"regime": "neutral", "ceiling": 0.5, "source": "default_stale"},
            )

    def test_compute_writes_valid_bull_posture(self):
        with TemporaryDirectory() as td:
            packet, out = Path(td) / "packet.json", Path(td) / "posture.json"
            now = 10_000
            write_json(packet, packet_doc())

            ok, result = posture.compute_posture(packet, out, now)
            raw = posture.load_raw(out)
            valid, errors = posture.validate(raw, now)

            self.assertTrue(ok, result)
            self.assertTrue(valid, errors)
            self.assertEqual(raw["author"], "deterministic")
            self.assertEqual(raw["regime"], "bull")
            self.assertEqual(raw["inventory_bias"], "hype")
            self.assertAlmostEqual(raw["deployment_ceiling_fraction"], 0.7)
            self.assertEqual(result["regime"], "bull")

    def test_compute_refuses_insufficient_coverage(self):
        with TemporaryDirectory() as td:
            packet, out = Path(td) / "packet.json", Path(td) / "posture.json"
            write_json(packet, packet_doc(coverage_days=49))

            ok, result = posture.compute_posture(packet, out, 10_000)

            self.assertFalse(ok)
            self.assertEqual(result["error"], "insufficient_coverage")
            self.assertFalse(out.exists())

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
