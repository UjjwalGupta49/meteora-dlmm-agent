"""Tests for scripts/lesson_lint.py."""
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import scripts.lesson_lint as ll


TODAY = dt.date(2026, 7, 4)
FUTURE = "2026-07-05"


def memory_with(section: str, bullet: str) -> str:
    return f"# Memory\n\n## {section}\n{bullet}\n"


def valid_line(tier: str = "hypothesis", n: int = 1, review: str = FUTURE) -> str:
    return (
        f"- [{tier}] fee routing improves outcomes "
        f"(n={n}, as_of=2026-07-04, src=ledger) | falsify: hit_rate<0.5 | review: {review}"
    )


class LessonLintTests(unittest.TestCase):
    def setUp(self):
        self.old_root = ll.ROOT
        self.temp = tempfile.TemporaryDirectory()
        ll.ROOT = Path(self.temp.name)

    def tearDown(self):
        ll.ROOT = self.old_root
        self.temp.cleanup()

    def codes_for(self, text: str) -> list[str]:
        report = ll.lint_text(text, today=TODAY, generated_at_ms=1)
        return [v["code"] for v in report["violations"]]

    def test_well_formed_lesson_passes(self):
        report = ll.lint_text(memory_with("Validated lessons", valid_line("confirmed", n=3)), today=TODAY, generated_at_ms=1)
        self.assertEqual(report["ok_count"], 1)
        self.assertEqual(report["violation_count"], 0)
        self.assertEqual(report["violations"], [])

    def test_each_lesson_violation_code_triggers(self):
        cases = {
            "missing_tier": "- proven claim without tier (n=1, as_of=2026-07-04, src=ledger) | falsify: x | review: 2026-07-05",
            "missing_evidence": "- [hypothesis] claim without evidence | falsify: x | review: 2026-07-05",
            "missing_falsify": "- [hypothesis] claim (n=1, as_of=2026-07-04, src=ledger) | review: 2026-07-05",
            "missing_review": "- [hypothesis] claim (n=1, as_of=2026-07-04, src=ledger) | falsify: x",
            "review_expired": valid_line("hypothesis", n=1, review="2026-07-03"),
            "tier_evidence_mismatch": valid_line("confirmed", n=2),
        }
        for code, line in cases.items():
            with self.subTest(code=code):
                self.assertEqual(self.codes_for(memory_with("Lessons", line)), [code])

    def test_exempt_sections_are_ignored(self):
        text = "\n".join([
            "# Memory",
            "",
            "## Repeated failure patterns",
            "- Watcher must not load signer material.",
            "",
        ])
        self.assertEqual(self.codes_for(text), [])

    def test_untiered_conviction_language_is_caught_outside_lesson_sections(self):
        text = "\n".join([
            "# Memory",
            "",
            "## Current stance",
            "- Book fully deployed on proven two_sided_spot_lp",
            "",
        ])
        self.assertEqual(self.codes_for(text), ["untier_conviction_language"])

    def test_tiered_conviction_language_passes_outside_lesson_sections(self):
        text = "\n".join([
            "# Memory",
            "",
            "## Current stance",
            "- [provisional] Book fully deployed on proven two_sided_spot_lp",
            "",
        ])
        self.assertEqual(self.codes_for(text), [])

    def test_summary_counts(self):
        text = "\n".join([
            "# Memory",
            "",
            "## Validated lessons",
            valid_line("confirmed", n=3),
            "- [hypothesis] claim without evidence | falsify: x | review: 2026-07-05",
            "",
            "## Current stance",
            "- default width remains 20.",
            "",
        ])
        report = ll.lint_text(text, today=TODAY, generated_at_ms=1)
        self.assertEqual(ll.summary(report), {
            "ok": False,
            "ok_count": 1,
            "violation_count": 2,
            "by_code": {"missing_evidence": 1, "untier_conviction_language": 1},
        })

    def test_main_writes_report_and_compact_summary(self):
        future_review = (dt.date.today() + dt.timedelta(days=1)).isoformat()
        (ll.ROOT / "MEMORY.md").write_text(memory_with("Lessons", valid_line("hypothesis", n=1, review=future_review)))
        argv = ["lesson_lint.py", "--print-summary"]
        out = io.StringIO()
        with patch.object(sys, "argv", argv), redirect_stdout(out):
            self.assertEqual(ll.main(), 0)
        written = json.loads((ll.ROOT / "state/lesson_lint.json").read_text())
        self.assertEqual(written["ok_count"], 1)
        self.assertEqual(written["violation_count"], 0)
        self.assertEqual(json.loads(out.getvalue()), {
            "ok": True,
            "ok_count": 1,
            "violation_count": 0,
            "by_code": {},
        })


if __name__ == "__main__":
    unittest.main()
