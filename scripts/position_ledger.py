#!/usr/bin/env python3
"""Deterministic per-position lifecycle ledger.

Rebuilds history/position_ledger.jsonl from market snapshots, executions, and
decisions. This is the ground truth the learning loops grade themselves
against. No LLM, no network. Idempotent: full rebuild each run.

Per position it records: pool, side (one_sided_usdc / one_sided_hype /
two_sided), entry/exit timestamps and values, bin width, % of observed
snapshots where the position was active at the active bin (earning), % of
snapshots economically out of range, fees observed (sum of positive claimable
deltas, robust to claims resetting the counter), execution event counts, and a
best-effort strategy_id joined from decision records near entry time.
"""
from __future__ import annotations
import argparse, json, os, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_jsonl(path: Path, limit: int | None = None):
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows[-limit:] if limit else rows


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, path)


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


def build_ledger(history_path: Path, executions_path: Path, decisions_path: Path):
    snaps = read_jsonl(history_path)
    book: dict[str, dict] = {}
    latest_ts = 0
    latest_positions: set[str] = set()

    for row in snaps:
        pkt = row.get('packet') or row
        ts = pkt.get('ts_ms')
        if not isinstance(ts, int) or ts <= 0:
            continue
        positions = (pkt.get('derived') or {}).get('positions') or []
        if ts >= latest_ts:
            latest_ts = ts
            latest_positions = {p.get('position') for p in positions if p.get('position')}
        for p in positions:
            key = p.get('position')
            if not key:
                continue
            rec = book.get(key)
            value = float(p.get('value_usd') or 0)
            claimable = float(p.get('claimable_fee_usd') or 0)
            if rec is None:
                width = None
                if isinstance(p.get('upperBinId'), int) and isinstance(p.get('lowerBinId'), int):
                    width = p['upperBinId'] - p['lowerBinId'] + 1
                rec = book[key] = {
                    'position': key,
                    'pool': p.get('pool'),
                    'side_at_entry': classify_side(p),
                    'bin_width': width,
                    'first_seen_ms': ts,
                    'entry_value_usd': value,
                    'snapshots': 0,
                    'snapshots_active': 0,
                    'snapshots_with_activity_data': 0,
                    'snapshots_econ_oor': 0,
                    'snapshots_with_econ_data': 0,
                    'fees_observed_usd': 0.0,
                    '_prev_claimable': claimable,
                }
            rec['snapshots'] += 1
            rec['last_seen_ms'] = ts
            rec['last_value_usd'] = value
            rec['last_claimable_fee_usd'] = claimable
            # Older packet schemas lack these fields entirely; only count
            # snapshots that actually carry the field, else active_time_pct
            # reads 0% for positions that demonstrably earned fees.
            if 'activeBinHasPositionLiquidity' in p:
                rec['snapshots_with_activity_data'] += 1
                if p.get('activeBinHasPositionLiquidity'):
                    rec['snapshots_active'] += 1
            if 'economically_out_of_range' in p:
                rec['snapshots_with_econ_data'] += 1
                if p.get('economically_out_of_range'):
                    rec['snapshots_econ_oor'] += 1
            delta = claimable - rec['_prev_claimable']
            if delta > 0:
                rec['fees_observed_usd'] += delta
            rec['_prev_claimable'] = claimable

    # Join execution events by position pubkey; harvest executor-recorded
    # attribution (strategyId/prediction) which outranks decision-time joins.
    exec_counts: dict[str, dict] = {}
    exec_attribution: dict[str, dict] = {}
    for e in read_jsonl(executions_path):
        result = e.get('result') if isinstance(e.get('result'), dict) else {}
        intent = e.get('intent') if isinstance(e.get('intent'), dict) else {}
        record = e.get('record') if isinstance(e.get('record'), dict) else {}
        rec_intent = record.get('intent') if isinstance(record.get('intent'), dict) else {}
        pos_key = result.get('position') or intent.get('position') or record.get('position')
        if not pos_key:
            continue
        action = e.get('action') or result.get('action') or record.get('action') or 'unknown'
        c = exec_counts.setdefault(pos_key, {})
        c[action] = c.get(action, 0) + 1
        for src in (intent, rec_intent, result):
            if src.get('strategyId'):
                exec_attribution.setdefault(pos_key, {})['strategy_id'] = src['strategyId']
            if src.get('prediction'):
                exec_attribution.setdefault(pos_key, {})['prediction'] = src['prediction']

    # Best-effort strategy join: nearest enter-ish decision within 30 min of entry.
    decisions = read_jsonl(decisions_path)
    enter_decisions = []
    for d in decisions:
        if str(d.get('action', '')).startswith('enter') or d.get('action') == 'rebalance':
            ts = d.get('ts_ms')
            if isinstance(ts, int):
                enter_decisions.append((ts, d))

    ledger = []
    for key, rec in book.items():
        rec.pop('_prev_claimable', None)
        rec['status'] = 'open' if key in latest_positions else 'closed'
        n_act = rec.get('snapshots_with_activity_data', 0)
        n_econ = rec.get('snapshots_with_econ_data', 0)
        rec['active_time_pct'] = round(100.0 * rec['snapshots_active'] / n_act, 2) if n_act else None
        rec['econ_oor_time_pct'] = round(100.0 * rec['snapshots_econ_oor'] / n_econ, 2) if n_econ else None
        rec['fees_observed_usd'] = round(rec['fees_observed_usd'], 4)
        rec['lifetime_hours'] = round((rec.get('last_seen_ms', rec['first_seen_ms']) - rec['first_seen_ms']) / 3600000.0, 2)
        deployed = rec.get('entry_value_usd') or 0
        hours = rec['lifetime_hours'] or 0
        rec['fee_yield_pct_per_day'] = round(100.0 * rec['fees_observed_usd'] / deployed / (hours / 24.0), 4) if deployed > 0 and hours >= 1 else None
        if rec['status'] == 'closed':
            rec['exit_value_usd'] = rec.get('last_value_usd')
            rec['realized_pnl_estimate_usd'] = round((rec.get('last_value_usd') or 0) - deployed + rec['fees_observed_usd'], 4)
        rec['execution_events'] = exec_counts.get(key) or {}
        strategy_id = None
        for ts, d in enter_decisions:
            if abs(ts - rec['first_seen_ms']) <= 30 * 60 * 1000:
                strategy_id = d.get('strategy_id') or (d.get('thesis_classification') if isinstance(d.get('thesis_classification'), str) else None)
                if strategy_id:
                    break
        attribution = exec_attribution.get(key) or {}
        rec['strategy_id'] = attribution.get('strategy_id') or strategy_id
        if attribution.get('prediction'):
            rec['prediction'] = attribution['prediction']
        ledger.append(rec)

    ledger.sort(key=lambda r: r['first_seen_ms'])
    return ledger, latest_ts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--history', default='history/market_snapshots.jsonl')
    ap.add_argument('--executions', default='logs/executions.jsonl')
    ap.add_argument('--decisions', default='logs/decisions.jsonl')
    ap.add_argument('--out', default='history/position_ledger.jsonl')
    ap.add_argument('--summary-out', default='state/position_ledger_summary.json')
    ap.add_argument('--print-summary', action='store_true')
    args = ap.parse_args()

    ledger, latest_ts = build_ledger(ROOT / args.history, ROOT / args.executions, ROOT / args.decisions)
    out_path = ROOT / args.out
    # Snapshot history rotates; closed positions that predate the live window
    # would silently vanish from a pure rebuild. Preserve prior ledger rows for
    # positions no longer visible in the current snapshot window.
    current_keys = {r['position'] for r in ledger}
    for old in read_jsonl(out_path):
        if old.get('position') and old['position'] not in current_keys:
            old['status'] = 'closed'
            old['from_rotated_history'] = True
            ledger.append(old)
    ledger.sort(key=lambda r: r.get('first_seen_ms') or 0)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix('.jsonl.tmp')
    tmp.write_text(''.join(json.dumps(r, sort_keys=True) + '\n' for r in ledger))
    os.replace(tmp, out_path)

    open_rows = [r for r in ledger if r['status'] == 'open']
    closed_rows = [r for r in ledger if r['status'] == 'closed']
    summary = {
        'generated_at_ms': int(time.time() * 1000),
        'latest_snapshot_ms': latest_ts,
        'positions_total': len(ledger),
        'positions_open': len(open_rows),
        'positions_closed': len(closed_rows),
        'open_value_usd': round(sum(r.get('last_value_usd') or 0 for r in open_rows), 2),
        'open_claimable_usd': round(sum(r.get('last_claimable_fee_usd') or 0 for r in open_rows), 2),
        'fees_observed_total_usd': round(sum(r['fees_observed_usd'] for r in ledger), 2),
        'open_econ_oor_now': sum(1 for r in open_rows if (r.get('econ_oor_time_pct') or 0) > 0 and r.get('snapshots_econ_oor', 0) > 0),
    }
    write_json(ROOT / args.summary_out, summary)
    if args.print_summary:
        print(json.dumps(summary, sort_keys=True, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
