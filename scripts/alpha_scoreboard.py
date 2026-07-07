#!/usr/bin/env python3
"""Alpha scoreboard: two north-star judgment metrics for trader and reflection.

Computes pnl_vs_hold_hype and owned/best-available 24h Fee/TVL tables from
the latest market packet, equity baseline, and equity curve. Everything else is diagnostic.
Missing inputs produce nulls; never crashes a fresh clone.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from collections import deque
from pathlib import Path

try:
    from scripts.equity_mark import compute_mark, with_benchmarks
except ModuleNotFoundError:
    from equity_mark import compute_mark, with_benchmarks

ROOT = Path(__file__).resolve().parents[1]
DAY_MS = 24 * 3600 * 1000
WEEK_MS = 7 * DAY_MS
DECISIONS_TAIL = 500
WEEKLY_NOTIFY_DEDUPE_SECONDS = 518400
CORRUPT_EQUITY_USD_FLOOR = 500
STOP_REASON_MARKERS = ('net_pnl_stop', 'full_fill_below')


def iter_jsonl(path: Path):
    if not path.exists():
        return
    with path.open() as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if isinstance(row, dict):
                yield row


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except Exception:
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, path)


def pool_fee_tvl_pct_24h(pool: dict) -> float | None:
    for key in ('fee_tvl_pct_24h', 'fee_tvl_24h_pct'):
        val = pool.get(key)
        if isinstance(val, (int, float)):
            return round(float(val), 4)
    fees = pool.get('fees_24h_usd')
    tvl = pool.get('tvl_usd')
    if isinstance(fees, (int, float)) and isinstance(tvl, (int, float)) and tvl > 0:
        return round(float(fees) / float(tvl) * 100.0, 4)
    vel = pool.get('fee_velocity_usd_per_hour')
    if isinstance(vel, (int, float)) and isinstance(tvl, (int, float)) and tvl > 0:
        return round(float(vel) * 24.0 / float(tvl) * 100.0, 4)
    return None


def owned_position_fee_yield_pct_day(positions: list) -> float | None:
    if not positions:
        return None
    fee_24h = 0.0
    value_sum = 0.0
    has_velocity = False
    for pos in positions:
        if not isinstance(pos, dict):
            continue
        value = pos.get('value_usd')
        if not isinstance(value, (int, float)) or value <= 0:
            continue
        value_sum += float(value)
        vel = pos.get('position_fee_velocity_usd_per_hour')
        if isinstance(vel, (int, float)):
            fee_24h += float(vel) * 24.0
            has_velocity = True
    if value_sum <= 0 or not has_velocity:
        return None
    return round(fee_24h / value_sum * 100.0, 4)


def pnl_vs_hold_hype_24h_delta(
    equity_path: Path,
    current_pnl: float | None,
    reference_ts_ms: int,
) -> float | None:
    if current_pnl is None:
        return None
    cutoff = reference_ts_ms - DAY_MS
    oldest = None
    for row in iter_jsonl(equity_path):
        ts = row.get('ts_ms')
        pnl = row.get('pnl_vs_hold_hype')
        if not isinstance(ts, int) or ts < cutoff:
            continue
        if not isinstance(pnl, (int, float)):
            continue
        if oldest is None or ts < oldest['ts_ms']:
            oldest = {'ts_ms': ts, 'pnl_vs_hold_hype': float(pnl)}
    if oldest is None:
        return None
    return round(current_pnl - oldest['pnl_vs_hold_hype'], 4)


def pools_by_fee_tvl(pools: list, pool_names: set[str] | None = None) -> list[dict]:
    out = []
    for pool in pools:
        if not isinstance(pool, dict):
            continue
        name = pool.get('pool')
        if pool_names is not None and name not in pool_names:
            continue
        if pool.get('pair_ok') is False:
            continue
        metric = pool_fee_tvl_pct_24h(pool)
        out.append({'pool': name, 'fee_tvl_pct_24h': metric})
    out.sort(key=lambda row: (row['fee_tvl_pct_24h'] is None, -(row['fee_tvl_pct_24h'] or 0)))
    return out


def baseline_complete(baseline) -> bool:
    return isinstance(baseline, dict) and isinstance(baseline.get('total_usd'), (int, float))


def read_jsonl_tail(path: Path, limit: int) -> list[dict]:
    rows: deque[dict] = deque(maxlen=limit)
    if not path.exists():
        return []
    try:
        with path.open() as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
    except Exception:
        pass
    return list(rows)


def core_pool_names(pools_path: Path) -> set[str]:
    data = load_json(pools_path, {})
    pools = data.get('pools') if isinstance(data, dict) else []
    if not isinstance(pools, list):
        return set()
    return {p for p in pools if isinstance(p, str)}


def decision_stop_reason(row: dict) -> bool:
    reason = row.get('reason')
    if isinstance(reason, str) and any(marker in reason for marker in STOP_REASON_MARKERS):
        return True
    for item in row.get('wake_reasons') or []:
        if isinstance(item, str) and any(marker in item for marker in STOP_REASON_MARKERS):
            return True
    return False


def compute_income_metrics(path: Path, now_ms: int) -> tuple[float | None, float | None]:
    if not path.exists():
        return None, None
    cutoff = now_ms - WEEK_MS
    swept = 0.0
    running_total = None
    for row in iter_jsonl(path):
        claimed = row.get('claimed_usd')
        ts = row.get('ts_ms')
        if isinstance(claimed, (int, float)) and isinstance(ts, (int, float)) and ts >= cutoff:
            swept += float(claimed)
        if isinstance(row.get('running_total_usd'), (int, float)):
            running_total = float(row['running_total_usd'])
    return round(swept, 4), round(running_total, 4) if running_total is not None else None


def compute_midcap_net_pct_per_day(path: Path, core_pools: set[str]) -> float | None:
    if not path.exists():
        return None
    rates: list[float] = []
    for row in iter_jsonl(path):
        if row.get('status') != 'closed':
            continue
        pool = row.get('pool')
        if not isinstance(pool, str) or pool in core_pools:
            continue
        pnl = row.get('realized_pnl_estimate_usd')
        deployed = row.get('entry_value_usd')
        opened = row.get('first_seen_ms')
        closed = row.get('last_seen_ms')
        if not all(isinstance(v, (int, float)) for v in (pnl, deployed, opened, closed)):
            continue
        if float(deployed) <= 0:
            continue
        lifetime_days = (float(closed) - float(opened)) / DAY_MS
        if lifetime_days <= 0:
            continue
        rates.append(float(pnl) / float(deployed) / lifetime_days * 100.0)
    if not rates:
        return None
    return round(sum(rates) / len(rates), 4)


def compute_stop_out_rate(path: Path, core_pools: set[str]) -> dict:
    if not path.exists():
        return {'stops': None, 'closes': None, 'rate': None}
    stops = 0
    closes = 0
    for row in read_jsonl_tail(path, DECISIONS_TAIL):
        if row.get('action') != 'close':
            continue
        pool = row.get('pool')
        if not isinstance(pool, str) or pool in core_pools:
            continue
        closes += 1
        if decision_stop_reason(row):
            stops += 1
    rate = round(stops / closes, 4) if closes else None
    return {'stops': stops, 'closes': closes, 'rate': rate}


def compute_scanner_precision(path: Path) -> float | None:
    if not path.exists():
        return None
    data = load_json(path, None)
    if not isinstance(data, dict):
        return None
    val = data.get('precision_24h')
    if not isinstance(val, (int, float)):
        return None
    return round(float(val), 4)


def compute_max_drawdown_pct(path: Path) -> float | None:
    if not path.exists():
        return None
    peak = None
    max_dd = 0.0
    saw_value = False
    for row in iter_jsonl(path):
        total = row.get('total_usd')
        if not isinstance(total, (int, float)) or float(total) < CORRUPT_EQUITY_USD_FLOOR:
            continue
        value = float(total)
        saw_value = True
        if peak is None or value > peak:
            peak = value
        if peak > 0:
            dd = (peak - value) / peak * 100.0
            if dd > max_dd:
                max_dd = dd
    if not saw_value:
        return None
    return round(max_dd, 4)


def compute_core_metrics(
    income_path: Path,
    position_path: Path,
    decisions_path: Path,
    paper_path: Path,
    pools_path: Path,
    equity_path: Path,
    now_ms: int,
) -> dict:
    missing_sources: list[str] = []
    if not income_path.exists():
        missing_sources.append('income_ledger')
    if not position_path.exists():
        missing_sources.append('position_ledger')
    if not decisions_path.exists():
        missing_sources.append('decisions')
    if not paper_path.exists():
        missing_sources.append('paper_summary')
    if not pools_path.exists():
        missing_sources.append('pools')
    if not equity_path.exists():
        missing_sources.append('equity_curve')

    core_pools = core_pool_names(pools_path) if pools_path.exists() else set()
    try:
        income_swept, income_running = compute_income_metrics(income_path, now_ms)
    except Exception:
        income_swept, income_running = None, None
    if not income_path.exists():
        income_swept = None
        income_running = None

    pools_available = pools_path.exists()
    try:
        midcap = compute_midcap_net_pct_per_day(position_path, core_pools) if pools_available else None
    except Exception:
        midcap = None
    if not position_path.exists():
        midcap = None

    try:
        stop_out = compute_stop_out_rate(decisions_path, core_pools) if pools_available else {'stops': None, 'closes': None, 'rate': None}
    except Exception:
        stop_out = {'stops': None, 'closes': None, 'rate': None}
    if not decisions_path.exists():
        stop_out = {'stops': None, 'closes': None, 'rate': None}

    try:
        scanner = compute_scanner_precision(paper_path)
    except Exception:
        scanner = None
    try:
        max_dd = compute_max_drawdown_pct(equity_path)
    except Exception:
        max_dd = None
    if not equity_path.exists():
        max_dd = None

    return {
        'income_swept_usd_7d': income_swept,
        'income_running_total_usd': income_running,
        'midcap_net_pct_per_day': midcap,
        'stop_out_rate': stop_out,
        'scanner_precision_24h': scanner,
        'max_drawdown_pct': max_dd,
        'missing_sources': sorted(missing_sources),
    }


def format_weekly_core_line(core_metrics: dict) -> str:
    income = core_metrics.get('income_swept_usd_7d')
    income_part = '—/7d' if income is None else f'${income}/7d'

    midcap = core_metrics.get('midcap_net_pct_per_day')
    midcap_part = '—%/d' if midcap is None else f'{midcap}%/d'

    stop_out = core_metrics.get('stop_out_rate') or {}
    stops = stop_out.get('stops')
    closes = stop_out.get('closes')
    if stops is None or closes is None:
        stops_part = '—/—'
    else:
        stops_part = f'{stops}/{closes}'

    scanner = core_metrics.get('scanner_precision_24h')
    scanner_part = '—%' if scanner is None else f'{scanner}%'

    max_dd = core_metrics.get('max_drawdown_pct')
    max_dd_part = '—%' if max_dd is None else f'{max_dd}%'

    return (
        f'income {income_part} | midcap {midcap_part} | stops {stops_part} | '
        f'scanner {scanner_part} | maxDD {max_dd_part}'
    )


def push_weekly_core_metrics(message: str, notify_runner=None) -> None:
    cmd = [
        'python3', 'scripts/notify.py',
        '--event', 'weekly_core_metrics',
        '--message', message,
        '--dedupe-key', 'weekly_core',
        '--min-interval-seconds', str(WEEKLY_NOTIFY_DEDUPE_SECONDS),
    ]
    runner = notify_runner or (lambda c: subprocess.run(
        c, cwd=str(ROOT), capture_output=True, timeout=30,
    ))
    try:
        runner(cmd)
    except Exception:
        pass


def build_scoreboard(
    packet_path: Path,
    baseline_path: Path,
    equity_path: Path,
    now_ms: int | None = None,
    income_ledger_path: Path | None = None,
    position_ledger_path: Path | None = None,
    decisions_path: Path | None = None,
    paper_summary_path: Path | None = None,
    pools_path: Path | None = None,
) -> dict:
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    packet = load_json(packet_path, {})
    mark = compute_mark(packet)
    baseline = load_json(baseline_path, None)

    derived = (packet.get('derived') or {}) if isinstance(packet, dict) else {}
    positions = derived.get('positions') or []
    pools = derived.get('pools') or []

    pnl_vs_hold_hype_usd = None
    equity_hype = None
    hype_share_pct_current = None
    inventory_gap_pct_current = None
    packet_ts_ms = packet.get('ts_ms') if isinstance(packet.get('ts_ms'), int) else None

    if mark is not None:
        equity_hype = mark.get('equity_hype')
        hype_share_pct_current = mark.get('hype_share_pct')
        inventory_gap_pct_current = mark.get('inventory_gap_pct')
        packet_ts_ms = mark.get('ts_ms')
        if baseline_complete(baseline):
            marked = with_benchmarks(mark, baseline)
            pnl_vs_hold_hype_usd = marked.get('pnl_vs_hold_hype')

    reference_ts = packet_ts_ms if packet_ts_ms is not None else now_ms
    owned_pool_names = {
        pos.get('pool') for pos in positions
        if isinstance(pos, dict) and pos.get('pool') is not None
    }
    owned_pools = pools_by_fee_tvl(pools, owned_pool_names)
    best_available = pools_by_fee_tvl(pools)[:5]

    income_ledger_path = income_ledger_path or ROOT / 'history/income_ledger.jsonl'
    position_ledger_path = position_ledger_path or ROOT / 'history/position_ledger.jsonl'
    decisions_path = decisions_path or ROOT / 'logs/decisions.jsonl'
    paper_summary_path = paper_summary_path or ROOT / 'research/paper_summary.json'
    pools_path = pools_path or ROOT / 'config/pools.json'

    core_metrics = compute_core_metrics(
        income_ledger_path,
        position_ledger_path,
        decisions_path,
        paper_summary_path,
        pools_path,
        equity_path,
        now_ms,
    )

    return {
        'generated_at_ms': now_ms,
        'packet_ts_ms': packet_ts_ms,
        'pnl_vs_hold_hype_usd': pnl_vs_hold_hype_usd,
        'pnl_vs_hold_hype_24h_delta_usd': pnl_vs_hold_hype_24h_delta(
            equity_path, pnl_vs_hold_hype_usd, reference_ts,
        ),
        'equity_hype': equity_hype,
        'hype_share_pct_current': hype_share_pct_current,
        'inventory_gap_pct_current': inventory_gap_pct_current,
        'owned_position_fee_yield_pct_day': owned_position_fee_yield_pct_day(positions),
        'owned_pools_24h_fee_tvl_pct': owned_pools,
        'best_available_pools_24h_fee_tvl_pct': best_available,
        'core_metrics': core_metrics,
        'judgment': {
            'score_metrics': [
                'pnl_vs_hold_hype_usd',
                'owned_pools_24h_fee_tvl_pct',
                'best_available_pools_24h_fee_tvl_pct',
            ],
            'diagnostic_fields': [
                'pnl_vs_hold_hype_24h_delta_usd',
                'equity_hype',
                'hype_share_pct_current',
                'inventory_gap_pct_current',
                'owned_position_fee_yield_pct_day',
            ],
            'note': (
                'Judgment scores are pnl_vs_hold_hype_usd and 24h fee/TVL context via '
                'owned_pools_24h_fee_tvl_pct and best_available_pools_24h_fee_tvl_pct; '
                'owned_position_fee_yield_pct_day is diagnostic (whether owned capital '
                'is actually earning).'
            ),
        },
    }


def compact_summary(report: dict) -> dict:
    return {
        'ok': True,
        'pnl_vs_hold_hype_usd': report['pnl_vs_hold_hype_usd'],
        'pnl_vs_hold_hype_24h_delta_usd': report['pnl_vs_hold_hype_24h_delta_usd'],
        'owned_position_fee_yield_pct_day': report['owned_position_fee_yield_pct_day'],
        'equity_hype': report['equity_hype'],
        'owned_pools_24h_fee_tvl_pct': report['owned_pools_24h_fee_tvl_pct'],
        'best_available_pools_24h_fee_tvl_pct': report['best_available_pools_24h_fee_tvl_pct'],
        'core_metrics': report['core_metrics'],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--packet', default='state/latest_market_packet.json')
    ap.add_argument('--baseline', default='state/equity_baseline.json')
    ap.add_argument('--equity', default='history/equity_curve.jsonl')
    ap.add_argument('--out', default='research/alpha_scoreboard.json')
    ap.add_argument('--income-ledger', default='history/income_ledger.jsonl')
    ap.add_argument('--position-ledger', default='history/position_ledger.jsonl')
    ap.add_argument('--decisions', default='logs/decisions.jsonl')
    ap.add_argument('--paper-summary', default='research/paper_summary.json')
    ap.add_argument('--pools', default='config/pools.json')
    ap.add_argument('--print-summary', action='store_true')
    ap.add_argument('--push-weekly', action='store_true')
    args = ap.parse_args()

    report = build_scoreboard(
        ROOT / args.packet,
        ROOT / args.baseline,
        ROOT / args.equity,
        income_ledger_path=ROOT / args.income_ledger,
        position_ledger_path=ROOT / args.position_ledger,
        decisions_path=ROOT / args.decisions,
        paper_summary_path=ROOT / args.paper_summary,
        pools_path=ROOT / args.pools,
    )
    write_json(ROOT / args.out, report)

    if args.push_weekly:
        push_weekly_core_metrics(format_weekly_core_line(report['core_metrics']))

    summary = compact_summary(report)
    if args.print_summary:
        print(json.dumps(summary, sort_keys=True, indent=1))
    else:
        print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
