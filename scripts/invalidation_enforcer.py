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
PRICE_LEG_STATE_PATH = ROOT / 'state' / 'price_leg_state.json'
DEFAULT_MAX_LOW_VELOCITY_HOURS = 6.0
PRICE_LEG_VALUE_STALE_MS = 30 * 60 * 1000
FULL_FILL_BELOW_DWELL_MS = 10 * 60 * 1000
NET_PNL_CONFIRM_MS = 5 * 60 * 1000


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def load_json_checked(path: Path, default):
    try:
        return json.loads(path.read_text()), None
    except Exception as exc:
        return default, exc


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
    execution = row.get('execution_status')
    return bool(isinstance(execution, dict) and execution.get('position') == position and action in ('close', 'rebalance'))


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


def _as_float(value):
    try:
        return float(value)
    except Exception:
        return None


def _ledger_by_position(ledger_rows: list) -> dict:
    out = {}
    for row in ledger_rows or []:
        if isinstance(row, dict) and row.get('position'):
            out[row['position']] = row
    return out


def _position_value_stale(row: dict, now_ms: int) -> bool:
    if row.get('stale') or row.get('value_stale') or row.get('packet_stale'):
        return True
    source_ts = row.get('source_ts_ms')
    if isinstance(source_ts, int) and now_ms - source_ts > PRICE_LEG_VALUE_STALE_MS:
        return True
    return False


def _full_fill_below(row: dict) -> bool:
    active = row.get('activeBinId')
    lower = row.get('lowerBinId')
    if not isinstance(active, int) or not isinstance(lower, int) or active >= lower:
        return False
    token_x = _as_float(row.get('tokenX_ui')) or 0.0
    token_y = _as_float(row.get('tokenY_ui')) or 0.0
    return token_x > 0 and token_y <= 0


def _notify_price_leg_unevaluable(notify_fn, position: str, detail: str) -> None:
    if notify_fn is None:
        return
    notify_fn(
        'price_leg_unevaluable',
        f"Price-leg stop for {position[:8]}... is not evaluable: {detail}.",
        f"price_leg_unevaluable:{position}",
        6 * 3600,
    )


def price_leg_due(
    registry: dict,
    open_positions: list,
    ledger_rows: list,
    state: dict,
    now_ms: int,
    cfg: dict,
    attempts: dict | None = None,
    notify_fn=None,
) -> list[dict]:
    if not isinstance(cfg, dict) or not cfg.get('enabled'):
        return []
    if not isinstance(registry, dict) or not isinstance(open_positions, list):
        return []
    if not isinstance(state, dict):
        state = {}

    open_by_position = {
        row.get('position'): row for row in open_positions
        if isinstance(row, dict) and row.get('position')
    }
    ledger_by_position = _ledger_by_position(ledger_rows)
    due = []
    attempts = attempts or {}

    for position, entry in registry.items():
        if not isinstance(entry, dict):
            continue
        open_row = open_by_position.get(position)
        if not open_row:
            state.pop(position, None)
            continue
        if _position_value_stale(open_row, now_ms):
            continue
        pool = entry.get('pool') or open_row.get('pool')
        if not pool:
            continue
        def _pos_state():
            got = state.setdefault(position, {})
            if not isinstance(got, dict):
                got = state[position] = {}
            return got

        stop_pct = entry.get('net_pnl_stop_pct')
        if stop_pct is not None:
            stop_pct = _as_float(stop_pct)
            ledger = ledger_by_position.get(position)
            deployed = _as_float((ledger or {}).get('entry_value_usd'))
            if not ledger or deployed is None or deployed <= 0:
                _pos_state().pop('net_pnl_breach_since_ms', None)
                _notify_price_leg_unevaluable(notify_fn, position, 'missing ledger row or nonpositive entry_value_usd')
            else:
                value = _as_float(open_row.get('value_usd'))
                claimable = _as_float(open_row.get('claimable_fee_usd')) or 0.0
                fees = _as_float(ledger.get('fees_observed_usd')) or 0.0
                if value is None or value <= 0:
                    # A fresh-looking row with value 0 is a price-feed outage signature,
                    # not a real -100%: closing on it would liquidate a healthy position.
                    # OOR/velocity legs still protect a genuinely dead position.
                    _pos_state().pop('net_pnl_breach_since_ms', None)
                    _notify_price_leg_unevaluable(notify_fn, position, 'missing_or_nonpositive_value_usd')
                else:
                    # fees_observed_usd already accrues observed claimable deltas, so adding
                    # live claimable slightly OVERSTATES PnL (stop fires marginally late).
                    # Spec-sanctioned; do not "fix" toward firing earlier without evidence.
                    net_pnl_pct = (value + claimable + fees - deployed) / deployed * 100.0
                    if stop_pct is not None and net_pnl_pct <= stop_pct:
                        since_ms = _pos_state().get('net_pnl_breach_since_ms')
                        if not isinstance(since_ms, int):
                            _pos_state()['net_pnl_breach_since_ms'] = now_ms
                        elif now_ms - since_ms >= NET_PNL_CONFIRM_MS:
                            item = {
                                'position': position,
                                'pool': pool,
                                'reason': 'net_pnl_stop',
                                'since_ms': since_ms,
                                'net_pnl_pct': net_pnl_pct,
                                'threshold': stop_pct,
                                'hours': (now_ms - since_ms) / 3600000.0,
                            }
                            if attempt_key(item) not in attempts:
                                due.append(item)
                    else:
                        _pos_state().pop('net_pnl_breach_since_ms', None)

        if entry.get('close_on_full_fill_below'):
            if _full_fill_below(open_row):
                since_ms = _pos_state().get('below_since_ms')
                if not isinstance(since_ms, int):
                    _pos_state()['below_since_ms'] = now_ms
                    continue
                if now_ms - since_ms >= FULL_FILL_BELOW_DWELL_MS:
                    item = {
                        'position': position,
                        'pool': pool,
                        'reason': 'full_fill_below',
                        'since_ms': since_ms,
                        'hours': (now_ms - since_ms) / 3600000.0,
                        'threshold': FULL_FILL_BELOW_DWELL_MS / 3600000.0,
                    }
                    if attempt_key(item) not in attempts:
                        due.append(item)
            else:
                _pos_state().pop('below_since_ms', None)

    for position in list(state):
        if position not in registry or position not in open_by_position or state.get(position) == {}:
            state.pop(position, None)
    return due


def price_leg_due_from_paths(
    registry_path: Path,
    open_positions_path: Path,
    ledger_path: Path,
    state_path: Path,
    now_ms: int,
    cfg: dict,
    attempts: dict | None = None,
    notify_fn=None,
) -> list[dict]:
    registry, registry_error = load_json_checked(Path(registry_path), {})
    if registry_error is not None:
        if notify_fn is not None:
            notify_fn(
                'price_leg_unevaluable',
                'Invalidation registry is unreadable; price-leg enforcement skipped.',
                'price_leg_registry_unreadable',
                6 * 3600,
            )
        return []
    open_positions = load_json(Path(open_positions_path), [])
    ledger_rows = read_jsonl_tail(Path(ledger_path), 500)
    state = load_json(Path(state_path), {})
    if not isinstance(state, dict):
        state = {}
    before = json.dumps(state, sort_keys=True, separators=(',', ':'))
    due = price_leg_due(registry, open_positions, ledger_rows, state, now_ms, cfg, attempts, notify_fn)
    after = json.dumps(state, sort_keys=True, separators=(',', ':'))
    if after != before:
        write_json(Path(state_path), state)
    return due


def attempt_key(item: dict) -> str:
    return f"{item['position']}:{item.get('reason', 'econ_oor')}:{item['since_ms']}"


def stdout_tail(text: str, limit: int = 300) -> str:
    return (text or '')[-limit:]


def close_command(item: dict) -> list[str]:
    cmd = ['python3', 'scripts/execution.py', 'close',
           '--pool', item['pool'], '--position', item['position']]
    reason = item.get('reason')
    if reason in ('net_pnl_stop', 'full_fill_below'):
        cmd += ['--override-min-lifetime', f'price_leg:{reason}']
    cmd.append('--submit')
    return cmd


def close_position(item: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        close_command(item),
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
    elif item.get('reason') == 'net_pnl_stop':
        rationale = (
            f"Deterministic invalidation close after net PnL stop "
            f"{item.get('net_pnl_pct', 0.0):.1f}% <= {item['threshold']:.1f}%."
        )
    elif item.get('reason') == 'full_fill_below':
        rationale = (
            f"Deterministic invalidation close after full-fill below range "
            f"dwell {item['hours']:.2f}h >= {item['threshold']:.2f}h."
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
    registry, registry_error = load_json_checked(ROOT / 'state' / 'invalidation_registry.json', {})
    open_positions = load_json(ROOT / 'state' / 'open_positions.json', [])
    decisions = read_jsonl_tail(ROOT / 'logs' / 'decisions.jsonl', 200)
    ledger_rows = read_jsonl_tail(ROOT / 'history' / 'position_ledger.jsonl', 500)
    price_state = load_json(PRICE_LEG_STATE_PATH, {})
    if not isinstance(price_state, dict):
        price_state = {}
    attempts = load_json(ATTEMPTS_PATH, {})
    if not isinstance(attempts, dict):
        attempts = {}

    now_ms = int(time.time() * 1000)
    if registry_error is not None:
        notify(
            'price_leg_unevaluable',
            'Invalidation registry is unreadable; price-leg enforcement skipped.',
            'price_leg_registry_unreadable',
            6 * 3600,
        )
        registry = {}
    due = enforcement_due(registry, open_positions, decisions, attempts, now_ms, cfg)
    before_price_state = json.dumps(price_state, sort_keys=True, separators=(',', ':')) if isinstance(price_state, dict) else ''
    due.extend(price_leg_due(registry, open_positions, ledger_rows, price_state, now_ms, cfg, attempts, notify))
    after_price_state = json.dumps(price_state, sort_keys=True, separators=(',', ':')) if isinstance(price_state, dict) else ''
    if after_price_state != before_price_state:
        write_json(PRICE_LEG_STATE_PATH, price_state)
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
        reason_label = {
            'low_velocity': 'low fee velocity',
            'net_pnl_stop': 'net PnL stop',
            'full_fill_below': 'full-fill below range',
        }.get(item.get('reason'), 'economically OOR')
        threshold_label = (
            f"{item['threshold']:.1f}%" if item.get('reason') == 'net_pnl_stop'
            else f"{item['threshold']:.1f}h"
        )
        notify(
            'invalidation_enforced',
            f"Position {item['position'][:8]}... deterministic close attempted after "
            f"{item['hours']:.1f}h {reason_label} (threshold {threshold_label}), rc={returncode}.",
            f"invalidation_enforced:{item['position']}",
            6 * 3600,
        )
        if proc is not None and result_ok(proc):
            enforced += 1

    print(json.dumps({'ok': True, 'due': len(due), 'enforced': enforced}, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
