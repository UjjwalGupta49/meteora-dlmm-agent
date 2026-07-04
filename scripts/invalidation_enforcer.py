#!/usr/bin/env python3
"""Deterministically close stale invalidated positions after LLM silence."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ATTEMPTS_PATH = ROOT / 'state' / 'invalidation_enforcements.json'
DEFAULT_MAX_LOW_VELOCITY_HOURS = 6.0


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=2) + '\n')
    os.replace(tmp, path)


def read_jsonl_tail(path: Path, limit: int) -> list[dict]:
    rows: deque[dict] = deque(maxlen=limit)
    try:
        with path.open() as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    rows.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        pass
    return list(rows)


def decision_acted_on_position(row: dict, position: str, since_ms: int) -> bool:
    ts = row.get('ts_ms')
    if not isinstance(ts, int) or ts < since_ms:
        return False
    action = row.get('action')
    if row.get('position') == position and action in ('close', 'rebalance', 'claim_fees'):
        return True
    execution = row.get('execution_status') or {}
    return bool(execution.get('position') == position and action in ('close', 'rebalance'))


def enforcement_due(
    registry: dict,
    open_positions: list,
    decision_rows: list,
    attempts: dict,
    now_ms: int,
    cfg: dict,
) -> list[dict]:
    if not isinstance(cfg, dict) or not cfg.get('enabled'):
        return []
    try:
        after_multiple = float(cfg.get('after_multiple') or 4)
    except Exception:
        after_multiple = 4.0

    open_by_position = {
        row.get('position'): row for row in open_positions
        if isinstance(row, dict) and row.get('position')
    }
    due = []
    for position, entry in (registry or {}).items():
        if not isinstance(entry, dict):
            continue
        open_row = open_by_position.get(position)
        if not open_row:
            continue
        pool = entry.get('pool') or open_row.get('pool')
        if not pool:
            continue
        clocks = [
            ('econ_oor', 'econ_oor_since_ms', 'max_econ_oor_hours', 2.0),
            ('low_velocity', 'low_velocity_since_ms', 'max_low_velocity_hours', DEFAULT_MAX_LOW_VELOCITY_HOURS),
        ]
        for reason, since_key, hours_key, default_hours in clocks:
            since_ms = entry.get(since_key)
            if not isinstance(since_ms, int):
                continue
            try:
                max_hours = float(entry.get(hours_key) or cfg.get(hours_key) or default_hours)
            except Exception:
                max_hours = default_hours
            hours = (now_ms - since_ms) / 3600000.0
            threshold = after_multiple * max_hours
            if hours < threshold:
                continue
            if any(decision_acted_on_position(row, position, since_ms) for row in decision_rows):
                continue
            key = f'{position}:{reason}:{since_ms}'
            legacy_key = f'{position}:{since_ms}'
            if key in (attempts or {}) or (reason == 'econ_oor' and legacy_key in (attempts or {})):
                continue
            due.append({
                'position': position,
                'pool': pool,
                'hours': hours,
                'threshold': threshold,
                'reason': reason,
                'since_ms': since_ms,
            })
    return due


def attempt_key(item: dict) -> str:
    return f"{item['position']}:{item.get('reason', 'econ_oor')}:{item['since_ms']}"


def stdout_tail(text: str, limit: int = 300) -> str:
    return (text or '')[-limit:]


def close_position(item: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        ['python3', 'scripts/execution.py', 'close',
         '--pool', item['pool'], '--position', item['position'], '--submit'],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
        timeout=300,
    )


def notify(event: str, message: str, dedupe_key: str, min_interval_seconds: int) -> None:
    try:
        subprocess.run(
            ['python3', 'scripts/notify.py', '--event', event, '--message', message,
             '--dedupe-key', dedupe_key, '--min-interval-seconds', str(min_interval_seconds)],
            cwd=str(ROOT),
            capture_output=True,
            timeout=30,
        )
    except Exception:
        pass


def journal_decision(item: dict, returncode: int) -> None:
    if item.get('reason') == 'low_velocity':
        rationale = (
            f"Deterministic invalidation close after low fee velocity "
            f"{item['hours']:.1f}h >= {item['threshold']:.1f}h."
        )
    else:
        rationale = (
            f"Deterministic invalidation close after economically OOR "
            f"{item['hours']:.1f}h >= {item['threshold']:.1f}h."
        )
    record = {
        'action': 'close',
        'strategy_id': 'deterministic_invalidation_close',
        'reason': item.get('reason', 'econ_oor'),
        'pool': item['pool'],
        'position': item['position'],
        'wake_reasons': ['invalidation_enforcement'],
        'rationale': rationale,
        'execution_status': {
            'position': item['position'],
            'returncode': returncode,
        },
    }
    subprocess.run(
        ['python3', 'scripts/journal.py', 'decisions', '--json',
         json.dumps(record, sort_keys=True, separators=(',', ':'))],
        cwd=str(ROOT),
        capture_output=True,
        timeout=30,
    )


def result_ok(proc: subprocess.CompletedProcess) -> bool:
    if proc.returncode != 0:
        return False
    try:
        payload = json.loads(proc.stdout or '{}')
    except Exception:
        return True
    return bool(payload.get('ok', True))


def main() -> int:
    argparse.ArgumentParser().parse_args()
    if (ROOT / 'state' / 'emergency_stop').exists():
        print(json.dumps({'ok': True, 'enforced': 0, 'reason': 'emergency_stop'}, sort_keys=True))
        return 0

    limits = load_json(ROOT / 'config' / 'trading_limits.json', {})
    cfg = limits.get('invalidation_enforcement')
    registry = load_json(ROOT / 'state' / 'invalidation_registry.json', {})
    open_positions = load_json(ROOT / 'state' / 'open_positions.json', [])
    decisions = read_jsonl_tail(ROOT / 'logs' / 'decisions.jsonl', 200)
    attempts = load_json(ATTEMPTS_PATH, {})
    if not isinstance(attempts, dict):
        attempts = {}

    now_ms = int(time.time() * 1000)
    due = enforcement_due(registry, open_positions, decisions, attempts, now_ms, cfg)
    enforced = 0
    for item in due:
        key = attempt_key(item)
        try:
            proc = close_position(item)
            attempts[key] = {
                'ts_ms': int(time.time() * 1000),
                'returncode': proc.returncode,
                'stdout_tail': stdout_tail(proc.stdout),
            }
        except Exception as exc:
            proc = None
            attempts[key] = {
                'ts_ms': int(time.time() * 1000),
                'returncode': None,
                'stdout_tail': '',
                'error': type(exc).__name__,
            }
        write_json(ATTEMPTS_PATH, attempts)

        returncode = proc.returncode if proc is not None else -1
        journal_decision(item, returncode)
        reason_label = 'low fee velocity' if item.get('reason') == 'low_velocity' else 'economically OOR'
        notify(
            'invalidation_enforced',
            f"Position {item['position'][:8]}... deterministic close attempted after "
            f"{item['hours']:.1f}h {reason_label} (threshold {item['threshold']:.1f}h), rc={returncode}.",
            f"invalidation_enforced:{item['position']}",
            6 * 3600,
        )
        if proc is not None and result_ok(proc):
            enforced += 1

    print(json.dumps({'ok': True, 'due': len(due), 'enforced': enforced}, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
