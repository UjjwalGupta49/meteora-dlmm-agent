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
import time
from pathlib import Path

try:
    from scripts.equity_mark import compute_mark, with_benchmarks
except ModuleNotFoundError:
    from equity_mark import compute_mark, with_benchmarks

ROOT = Path(__file__).resolve().parents[1]
DAY_MS = 24 * 3600 * 1000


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


def build_scoreboard(
    packet_path: Path,
    baseline_path: Path,
    equity_path: Path,
    now_ms: int | None = None,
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
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--packet', default='state/latest_market_packet.json')
    ap.add_argument('--baseline', default='state/equity_baseline.json')
    ap.add_argument('--equity', default='history/equity_curve.jsonl')
    ap.add_argument('--out', default='research/alpha_scoreboard.json')
    ap.add_argument('--print-summary', action='store_true')
    args = ap.parse_args()

    report = build_scoreboard(
        ROOT / args.packet,
        ROOT / args.baseline,
        ROOT / args.equity,
    )
    write_json(ROOT / args.out, report)

    summary = compact_summary(report)
    if args.print_summary:
        print(json.dumps(summary, sort_keys=True, indent=1))
    else:
        print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
