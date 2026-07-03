#!/usr/bin/env python3
"""Grade entry/rebalance predictions against realized outcomes.

Reads decision records and executor intents, compares machine-checkable
prediction_check objects (or marks free-text predictions ungradeable), and
appends rows to history/prediction_grades.jsonl. Idempotent on
decision_ts_ms+position. No LLM, no network.
"""
from __future__ import annotations
import argparse, json, os, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HORIZON_HOURS = 72
SUPPORTED_METRICS = {'position_fee_velocity_usd_per_hour'}
COMPARE_OPS = {'>', '>=', '<', '<='}


def iter_jsonl(path: Path):
    if not path.exists():
        return
    with path.open() as f:
        for line in f:
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except Exception:
                continue


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as f:
        f.write(json.dumps(row, sort_keys=True) + '\n')


def classify_side(pos: dict) -> str:
    x = float(pos.get('tokenX_ui') or 0)
    y = float(pos.get('tokenY_ui') or 0)
    if x > 0 and y > 0:
        return 'two_sided'
    if y > 0:
        return 'one_sided_usdc'
    if x > 0:
        return 'one_sided_hype'
    return 'unknown'


def compare_realized(op: str, realized: float, threshold: float) -> bool | None:
    if op not in COMPARE_OPS:
        return None
    try:
        if op == '>':
            return realized > threshold
        if op == '>=':
            return realized >= threshold
        if op == '<':
            return realized < threshold
        if op == '<=':
            return realized <= threshold
    except TypeError:
        return None
    return None


def intent_attribution(intent: dict) -> tuple[str | None, str | None, dict | None]:
    add = intent.get('rebalance_add') if isinstance(intent.get('rebalance_add'), dict) else {}
    strategy_id = intent.get('strategyId') or intent.get('strategy_id') or add.get('strategyId') or add.get('strategy_id')
    prediction = intent.get('prediction') or add.get('prediction')
    check = intent.get('prediction_check') or intent.get('predictionCheck') or add.get('prediction_check') or add.get('predictionCheck')
    return strategy_id, prediction, check if isinstance(check, dict) else None


def collect_intent_positions(executions_path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for row in iter_jsonl(executions_path):
        if row.get('event') != 'execution_result':
            continue
        action = row.get('action')
        if action not in ('enter', 'rebalance', 'rebalance_add'):
            continue
        result = row.get('result') if isinstance(row.get('result'), dict) else {}
        pos = result.get('position')
        intent_id = row.get('intent_id')
        if intent_id and pos:
            out[str(intent_id)] = pos
    return out


def add_candidate(candidates: dict[tuple[int, str], dict], key: tuple[int, str], row: dict) -> None:
    existing = candidates.get(key)
    if existing is None:
        candidates[key] = row
        return
    for field in ('pool', 'strategy_id', 'side', 'prediction', 'prediction_check'):
        if existing.get(field) in (None, '', {}) and row.get(field) not in (None, '', {}):
            existing[field] = row[field]


def collect_predictions(decisions_path: Path, executions_path: Path) -> list[dict]:
    intent_positions = collect_intent_positions(executions_path)
    candidates: dict[tuple[int, str], dict] = {}

    for d in iter_jsonl(decisions_path):
        action = str(d.get('action') or '')
        if action not in ('enter', 'rebalance'):
            continue
        position = d.get('position') or intent_positions.get(str(d.get('intent_id') or d.get('intentId') or ''))
        intent_id = d.get('intent_id') or d.get('intentId')
        if not position and not intent_id:
            continue
        ts = d.get('ts_ms')
        if not isinstance(ts, int):
            continue
        if not position:
            continue
        key = (ts, str(position))
        add_candidate(candidates, key, {
            'decision_ts_ms': ts,
            'position': str(position),
            'pool': d.get('pool'),
            'strategy_id': d.get('strategy_id') or d.get('strategyId'),
            'side': d.get('side'),
            'prediction': d.get('prediction'),
            'prediction_check': d.get('prediction_check') or d.get('predictionCheck'),
        })

    for row in iter_jsonl(executions_path):
        event = row.get('event')
        if event == 'pending_terminal':
            rec = row.get('record') if isinstance(row.get('record'), dict) else {}
            action = rec.get('action')
            if action not in ('enter', 'rebalance'):
                continue
            intent = rec.get('intent') if isinstance(rec.get('intent'), dict) else {}
            position = rec.get('position') or intent.get('position')
            ts = rec.get('created_at_ms') or row.get('ts_ms')
            if not isinstance(ts, int):
                continue
            strategy_id, prediction, check = intent_attribution(intent)
            if not position:
                continue
            key = (ts, str(position))
            add_candidate(candidates, key, {
                'decision_ts_ms': ts,
                'position': str(position),
                'pool': rec.get('pool') or intent.get('pool'),
                'strategy_id': strategy_id,
                'side': None,
                'prediction': prediction,
                'prediction_check': check,
            })
        elif event == 'execution_result':
            action = row.get('action')
            if action not in ('enter', 'rebalance', 'rebalance_add'):
                continue
            result = row.get('result') if isinstance(row.get('result'), dict) else {}
            position = result.get('position')
            ts = row.get('ts_ms')
            if not isinstance(ts, int) or not position:
                continue
            key = (ts, str(position))
            add_candidate(candidates, key, {
                'decision_ts_ms': ts,
                'position': str(position),
                'pool': result.get('pool'),
                'strategy_id': None,
                'side': None,
                'prediction': None,
                'prediction_check': None,
            })

    return sorted(candidates.values(), key=lambda r: r['decision_ts_ms'])


def load_graded_keys(grades_path: Path) -> set[tuple[int, str]]:
    keys: set[tuple[int, str]] = set()
    for row in iter_jsonl(grades_path):
        ts = row.get('decision_ts_ms')
        pos = row.get('position')
        if isinstance(ts, int) and pos:
            keys.add((ts, str(pos)))
    return keys


def load_ledger(ledger_path: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for row in iter_jsonl(ledger_path):
        pos = row.get('position')
        if pos:
            out[str(pos)] = row
    return out


def position_claimable_series(
    features_path: Path,
    positions: set[str],
    entry_ms_by_position: dict[str, list[int]],
    min_ts: int,
    max_ts: int,
) -> tuple[dict[str, list[tuple[int, float]]], dict[tuple[str, int], str]]:
    series: dict[str, list[tuple[int, float]]] = {p: [] for p in positions}
    pending: dict[str, list[int]] = {
        p: sorted(set(entries))
        for p, entries in entry_ms_by_position.items()
        if p in positions
    }
    side_idx: dict[str, int] = {p: 0 for p in pending}
    side_at_entry: dict[tuple[str, int], str] = {}

    for row in iter_jsonl(features_path):
        pkt = row.get('packet') if isinstance(row.get('packet'), dict) else row
        ts = pkt.get('ts_ms')
        if not isinstance(ts, int) or ts < min_ts or ts > max_ts:
            continue
        for p in (pkt.get('derived') or {}).get('positions') or []:
            key = p.get('position')
            if key not in positions:
                continue
            series[key].append((ts, float(p.get('claimable_fee_usd') or 0)))
            if key not in pending:
                continue
            entries = pending[key]
            idx = side_idx[key]
            while idx < len(entries) and ts >= entries[idx]:
                side_at_entry[(key, entries[idx])] = classify_side(p)
                idx += 1
            side_idx[key] = idx

    for key in series:
        series[key].sort(key=lambda t: t[0])
    return series, side_at_entry


def features_realized(series: list[tuple[int, float]], entry_ms: int, deadline_ms: int,
                      horizon_hours: float) -> tuple[float | None, str | None]:
    if not series or horizon_hours <= 0:
        return None, None
    entry_claimable = None
    deadline_claimable = None
    saw_decrease = False
    prev = None
    for ts, claimable in series:
        if ts < entry_ms:
            continue
        if ts > deadline_ms:
            break
        if entry_claimable is None:
            entry_claimable = claimable
            prev = claimable
        if prev is not None and claimable < prev:
            saw_decrease = True
        prev = claimable
        deadline_claimable = claimable
    if entry_claimable is None:
        return None, None
    if deadline_claimable is None or saw_decrease:
        return None, 'ledger'
    return (deadline_claimable - entry_claimable) / horizon_hours, 'features'


def ledger_realized(ledger_row: dict) -> float | None:
    fees = ledger_row.get('fees_observed_usd')
    hours = ledger_row.get('lifetime_hours')
    if not isinstance(fees, (int, float)) or not isinstance(hours, (int, float)) or hours <= 0:
        return None
    return float(fees) / float(hours)


def grade_prediction(pred: dict, now_ms: int, ledger: dict[str, dict],
                     claimable_series: dict[str, list[tuple[int, float]]],
                     side_at_entry: dict[tuple[str, int], str]) -> dict | None:
    check = pred.get('prediction_check') if isinstance(pred.get('prediction_check'), dict) else None
    horizon_hours = float(check.get('horizon_hours')) if check and check.get('horizon_hours') is not None else DEFAULT_HORIZON_HOURS
    entry_ms = pred['decision_ts_ms']
    deadline_ms = entry_ms + int(horizon_hours * 3600 * 1000)
    if deadline_ms > now_ms:
        return None

    ts_ms = int(time.time() * 1000)
    side = pred.get('side') or side_at_entry.get((pred['position'], entry_ms))
    base = {
        'ts_ms': ts_ms,
        'position': pred['position'],
        'pool': pred.get('pool'),
        'strategy_id': pred.get('strategy_id'),
        'side': side,
        'prediction': pred.get('prediction'),
        'prediction_check': check,
        'deadline_ms': deadline_ms,
        'decision_ts_ms': entry_ms,
    }

    if not check:
        return {**base, 'realized_value': None, 'verdict': 'ungradeable_freetext', 'basis': 'none'}

    metric = check.get('metric')
    op = check.get('op')
    threshold = check.get('value')
    if metric not in SUPPORTED_METRICS or op not in COMPARE_OPS or not isinstance(threshold, (int, float)):
        return {**base, 'realized_value': None, 'verdict': 'no_data', 'basis': 'none'}

    series = claimable_series.get(pred['position']) or []
    ledger_row = ledger.get(pred['position'])
    if (
        ledger_row
        and ledger_row.get('status') == 'closed'
        and isinstance(ledger_row.get('last_seen_ms'), int)
        and ledger_row['last_seen_ms'] < deadline_ms
    ):
        realized = ledger_realized(ledger_row)
        basis = 'ledger' if realized is not None else 'none'
    else:
        realized, basis_hint = features_realized(series, entry_ms, deadline_ms, horizon_hours)
        basis = basis_hint or 'none'
        if basis_hint == 'ledger' or realized is None:
            ledger_row = ledger.get(pred['position'])
            if ledger_row:
                realized = ledger_realized(ledger_row)
                basis = 'ledger' if realized is not None else 'none'
            else:
                realized = None
                basis = 'none'

    if realized is None:
        return {**base, 'realized_value': None, 'verdict': 'no_data', 'basis': basis}

    hit = compare_realized(str(op), realized, float(threshold))
    if hit is None:
        return {**base, 'realized_value': round(realized, 6), 'verdict': 'no_data', 'basis': basis}
    return {
        **base,
        'realized_value': round(realized, 6),
        'verdict': 'hit' if hit else 'miss',
        'basis': basis,
    }


def grade_all(decisions_path: Path, executions_path: Path, features_path: Path,
              ledger_path: Path, grades_path: Path, now_ms: int | None = None) -> tuple[list[dict], dict]:
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    graded_keys = load_graded_keys(grades_path)
    predictions = collect_predictions(decisions_path, executions_path)
    ledger = load_ledger(ledger_path)

    if predictions:
        min_ts = min(p['decision_ts_ms'] for p in predictions)
        max_ts = max(p['decision_ts_ms'] + int(
            (float((p.get('prediction_check') or {}).get('horizon_hours') or DEFAULT_HORIZON_HOURS)) * 3600 * 1000
        ) for p in predictions)
        positions = {p['position'] for p in predictions}
        entry_ms_by_position: dict[str, list[int]] = {}
        for p in predictions:
            entry_ms_by_position.setdefault(p['position'], []).append(p['decision_ts_ms'])
        claimable_series, side_at_entry = position_claimable_series(
            features_path, positions, entry_ms_by_position, min_ts, max_ts,
        )
    else:
        claimable_series = {}
        side_at_entry = {}

    new_rows: list[dict] = []
    counts = {'graded_total': 0, 'hits': 0, 'misses': 0, 'ungradeable': 0, 'no_data': 0}

    for pred in predictions:
        key = (pred['decision_ts_ms'], pred['position'])
        if key in graded_keys:
            continue
        row = grade_prediction(pred, now_ms, ledger, claimable_series, side_at_entry)
        if row is None:
            continue
        new_rows.append(row)
        graded_keys.add(key)
        counts['graded_total'] += 1
        verdict = row.get('verdict')
        if verdict == 'hit':
            counts['hits'] += 1
        elif verdict == 'miss':
            counts['misses'] += 1
        elif verdict == 'ungradeable_freetext':
            counts['ungradeable'] += 1
        elif verdict == 'no_data':
            counts['no_data'] += 1

    for row in new_rows:
        append_jsonl(grades_path, row)

    hit_rate = round(counts['hits'] / (counts['hits'] + counts['misses']), 4) if (counts['hits'] + counts['misses']) else None
    summary = {
        'graded_total': counts['graded_total'],
        'hits': counts['hits'],
        'misses': counts['misses'],
        'ungradeable': counts['ungradeable'],
        'no_data': counts['no_data'],
        'hit_rate': hit_rate,
    }
    return new_rows, summary


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--decisions', default='logs/decisions.jsonl')
    ap.add_argument('--executions', default='logs/executions.jsonl')
    ap.add_argument('--features', default='history/features.jsonl')
    ap.add_argument('--ledger', default='history/position_ledger.jsonl')
    ap.add_argument('--out', default='history/prediction_grades.jsonl')
    ap.add_argument('--print-summary', action='store_true')
    args = ap.parse_args()

    _, summary = grade_all(
        ROOT / args.decisions,
        ROOT / args.executions,
        ROOT / args.features,
        ROOT / args.ledger,
        ROOT / args.out,
    )
    if args.print_summary:
        print(json.dumps(summary, sort_keys=True, indent=1))
    else:
        print(json.dumps({'ok': True, **summary}, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
