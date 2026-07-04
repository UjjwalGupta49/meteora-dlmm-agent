#!/usr/bin/env python3
"""Deterministic MEMORY.md lesson hygiene reporter."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

LESSON_SECTIONS = {'Lessons', 'Validated lessons', 'Active hypotheses', 'Quarantine'}
TIERS = {'hypothesis', 'provisional', 'confirmed', 'retired'}

SECTION_RE = re.compile(r'^##\s+(.+?)\s*$')
TIER_RE = re.compile(r'^-\s+\[(?P<tier>[a-z_]+)\]\s+')
EVIDENCE_RE = re.compile(r'\(n=(?P<n>\d+),\s*as_of=\d{4}-\d{2}-\d{2},\s*src=[^)]+\)')
FALSIFY_RE = re.compile(r'\|\s*falsify:\s*\S+')
REVIEW_RE = re.compile(r'\|\s*review:\s*(?P<date>\d{4}-\d{2}-\d{2})\s*$')
ABSOLUTE_RE = re.compile(r'\b(?:never|always|must|do not|default remain)\b', re.IGNORECASE)
UNTIERED_CONVICTION_RE = re.compile(r'\b(?:proven|confirmed|always|never|default(?:\s+remain)?)\b', re.IGNORECASE)


def excerpt(line: str) -> str:
    return line.strip()[:80]


def classify_lesson(line: str, today: dt.date) -> str | None:
    tier_match = TIER_RE.search(line)
    if not tier_match or tier_match.group('tier') not in TIERS:
        return 'missing_tier'
    tier = tier_match.group('tier')
    evidence_match = EVIDENCE_RE.search(line)
    if not evidence_match:
        return 'missing_evidence'
    if not FALSIFY_RE.search(line):
        return 'missing_falsify'
    review_match = REVIEW_RE.search(line)
    if not review_match:
        return 'missing_review'
    try:
        review_date = dt.date.fromisoformat(review_match.group('date'))
    except ValueError:
        return 'missing_review'
    if review_date < today:
        return 'review_expired'
    if tier in {'confirmed', 'provisional'} and int(evidence_match.group('n')) < 3:
        return 'tier_evidence_mismatch'
    if ABSOLUTE_RE.search(line) and not tier_match:
        return 'absolute_without_tier'
    return None


def lint_text(text: str, today: dt.date | None = None, generated_at_ms: int | None = None) -> dict:
    today = today or dt.date.today()
    generated_at_ms = generated_at_ms if generated_at_ms is not None else int(time.time() * 1000)
    section = None
    ok_count = 0
    violations = []

    for line_no, line in enumerate(text.splitlines(), start=1):
        section_match = SECTION_RE.match(line)
        if section_match:
            section = section_match.group(1)
            continue
        stripped = line.lstrip()
        if not stripped.startswith('- '):
            continue

        if section in LESSON_SECTIONS:
            code = classify_lesson(stripped, today)
            if code is None:
                ok_count += 1
            else:
                violations.append({
                    'section': section,
                    'line_no': line_no,
                    'code': code,
                    'excerpt': excerpt(stripped),
                })
        elif (
            section not in LESSON_SECTIONS
            and UNTIERED_CONVICTION_RE.search(stripped)
            and not any(f'[{tier}]' in stripped for tier in TIERS)
        ):
            violations.append({
                'section': section,
                'line_no': line_no,
                'code': 'untier_conviction_language',
                'excerpt': excerpt(stripped),
            })

    return {
        'generated_at_ms': generated_at_ms,
        'ok_count': ok_count,
        'violation_count': len(violations),
        'violations': violations,
    }


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, path)


def summary(report: dict) -> dict:
    by_code = Counter(v.get('code') for v in report.get('violations', []) if v.get('code'))
    violation_count = int(report.get('violation_count') or len(report.get('violations', [])))
    return {
        'ok': violation_count == 0,
        'ok_count': int(report.get('ok_count') or 0),
        'violation_count': violation_count,
        'by_code': dict(sorted(by_code.items())),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--memory', default='MEMORY.md')
    parser.add_argument('--out', default='state/lesson_lint.json')
    parser.add_argument('--print-summary', action='store_true')
    args = parser.parse_args()

    try:
        text = (ROOT / args.memory).read_text()
    except Exception:
        text = ''
    report = lint_text(text)
    write_json(ROOT / args.out, report)

    if args.print_summary:
        print(json.dumps(summary(report), sort_keys=True, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
