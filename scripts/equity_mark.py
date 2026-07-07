#!/usr/bin/env python3
"""Equity mark + benchmarks.

Appends a portfolio equity row to history/equity_curve.jsonl (throttled, default
hourly) computed from the latest market packet: wallet USDC + HYPE, position
values, claimable fees. SOL is tracked separately as gas reserve, not counted
in USD equity.

Benchmarks are computed against a persisted inception baseline
(state/equity_baseline.json, created on first run):
  bench_hold_usdc  — capital parked in USDC (constant)
  bench_hold_5050  — half USDC, half HYPE bought at inception price
  bench_hold_hype  — all-in HYPE bought at inception price
  bench_passive_lp — wide two-sided LP opened once at inception, never touched
This gives every LLM job a one-line answer to "are we beating doing nothing?"
"""
from __future__ import annotations
import argparse, json, math, os, time
from pathlib import Path

PASSIVE_LP_RANGE_LOW = 0.75
PASSIVE_LP_RANGE_HIGH = 1.33
MAX_ACCRUAL_GAP_HOURS = 2.0

ROOT = Path(__file__).resolve().parents[1]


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


def compute_mark(packet: dict) -> dict | None:
    derived = packet.get('derived') or {}
    wallet = derived.get('wallet') or {}
    positions = derived.get('positions') or []
    hype_price = derived.get('hype_price_usd')
    ts = packet.get('ts_ms')
    if not isinstance(ts, int) or not isinstance(hype_price, (int, float)) or hype_price <= 0:
        return None
    usdc = float(wallet.get('usdc_balance') or 0)
    hype = float(wallet.get('hype_balance') or 0)
    pos_value = sum(float(p.get('value_usd') or 0) for p in positions)
    claimable = sum(float(p.get('claimable_fee_usd') or 0) for p in positions)
    wallet_hype_usd = hype * hype_price
    pos_hype_usd = sum(
        float(p.get('tokenX_ui') or 0) * hype_price
        for p in positions
        if p.get('tokenXMint') == '98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g'
        or (p.get('tokenXMint') is None and not p.get('non_core'))
    )
    hype_exposure_usd = wallet_hype_usd + pos_hype_usd
    total_usd = usdc + wallet_hype_usd + pos_value + claimable
    hype_share_pct = round(100 * hype_exposure_usd / total_usd, 2) if total_usd > 0 else 0
    return {
        'ts_ms': ts,
        'hype_price_usd': hype_price,
        'wallet_usdc': round(usdc, 4),
        'wallet_hype_usd': round(wallet_hype_usd, 4),
        'positions_value_usd': round(pos_value, 4),
        'claimable_usd': round(claimable, 4),
        'sol_balance': wallet.get('sol_balance'),
        'total_usd': round(total_usd, 4),
        'position_count': len(positions),
        'hype_exposure_usd': round(hype_exposure_usd, 4),
        'hype_share_pct': hype_share_pct,
        'inventory_gap_pct': round(100 - hype_share_pct, 2),
        'equity_hype': round(total_usd / hype_price, 6),
    }


def passive_lp_value(b_total: float, r: float) -> float:
    """Wide-range LP mark via constant-product IL proxy: b_total * 2√r/(1+r)."""
    if r < PASSIVE_LP_RANGE_LOW:
        boundary = b_total * (2 * math.sqrt(PASSIVE_LP_RANGE_LOW)) / (1 + PASSIVE_LP_RANGE_LOW)
        return boundary * r / PASSIVE_LP_RANGE_LOW
    if r > PASSIVE_LP_RANGE_HIGH:
        return b_total * (2 * math.sqrt(PASSIVE_LP_RANGE_HIGH)) / (1 + PASSIVE_LP_RANGE_HIGH)
    return b_total * (2 * math.sqrt(r)) / (1 + r)


def ensure_passive_lp_baseline(baseline: dict, mark: dict) -> dict:
    baseline = dict(baseline)
    if 'passive_lp_fees_usd' not in baseline:
        baseline['passive_lp_fees_usd'] = 0.0
    if 'passive_lp_last_ts_ms' not in baseline:
        baseline['passive_lp_last_ts_ms'] = baseline.get('inception_ts_ms', mark['ts_ms'])
    return baseline


def pool_tvl_usd(packet: dict) -> float | None:
    pools = (packet.get('derived') or {}).get('pools') or []
    if not pools:
        return None
    best = max(pools, key=lambda p: float(p.get('tvl_usd') or 0))
    tvl = float(best.get('tvl_usd') or 0)
    return tvl if tvl > 0 else None


def accrue_passive_lp_fees(baseline: dict, packet: dict, mark: dict) -> dict:
    baseline = ensure_passive_lp_baseline(baseline, mark)
    b_price = float(baseline['hype_price_usd'])
    price = mark['hype_price_usd']
    r = price / b_price if b_price > 0 else 1.0
    ts = mark['ts_ms']
    last_ts = int(baseline['passive_lp_last_ts_ms'])
    if ts > last_ts and PASSIVE_LP_RANGE_LOW <= r <= PASSIVE_LP_RANGE_HIGH:
        hours = min((ts - last_ts) / 3_600_000.0, MAX_ACCRUAL_GAP_HOURS)
        tvl = pool_tvl_usd(packet)
        fee_vel = float(((packet.get('derived') or {}).get('fee_generation') or {})
                        .get('fee_velocity_usd_per_hour') or 0)
        if tvl and fee_vel > 0:
            share = float(baseline['total_usd']) / tvl
            baseline['passive_lp_fees_usd'] = float(baseline['passive_lp_fees_usd']) + fee_vel * share * hours
    if ts >= last_ts:
        baseline['passive_lp_last_ts_ms'] = ts
    return baseline


def with_benchmarks(mark: dict, baseline: dict) -> dict:
    baseline = ensure_passive_lp_baseline(baseline, mark)
    b_total = float(baseline['total_usd'])
    b_price = float(baseline['hype_price_usd'])
    price_ratio = mark['hype_price_usd'] / b_price if b_price > 0 else 1.0
    bench_usdc = b_total
    bench_5050 = b_total / 2.0 + (b_total / 2.0) * price_ratio
    bench_hold_hype = b_total * price_ratio
    bench_passive = passive_lp_value(b_total, price_ratio) + float(baseline['passive_lp_fees_usd'])
    mark = dict(mark)
    mark['bench_hold_usdc'] = round(bench_usdc, 4)
    mark['bench_hold_5050'] = round(bench_5050, 4)
    mark['bench_hold_hype'] = round(bench_hold_hype, 4)
    mark['bench_passive_lp'] = round(bench_passive, 4)
    mark['pnl_vs_usdc'] = round(mark['total_usd'] - bench_usdc, 4)
    mark['pnl_vs_5050'] = round(mark['total_usd'] - bench_5050, 4)
    mark['pnl_vs_hold_hype'] = round(mark['total_usd'] - bench_hold_hype, 4)
    mark['pnl_vs_passive_lp'] = round(mark['total_usd'] - bench_passive, 4)
    return mark


def backfill(history_path: Path, baseline_path: Path, out_path: Path, min_interval_ms: int) -> dict:
    """Rebuild the whole equity curve from snapshot history; baseline = first valid mark."""
    rows_out = []
    baseline = None
    last_ts = 0
    for line in history_path.read_text().splitlines() if history_path.exists() else []:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        packet = row.get('packet') if isinstance(row.get('packet'), dict) else row
        mark = compute_mark(packet or {})
        if mark is None:
            continue
        if baseline is None:
            baseline = {'inception_ts_ms': mark['ts_ms'], 'total_usd': mark['total_usd'],
                        'hype_price_usd': mark['hype_price_usd'], 'sol_balance': mark['sol_balance'],
                        'note': 'backfilled from first valid history snapshot'}
            baseline['passive_lp_fees_usd'] = 0.0
            baseline['passive_lp_last_ts_ms'] = mark['ts_ms']
        if mark['ts_ms'] - last_ts < min_interval_ms:
            continue
        baseline = accrue_passive_lp_fees(baseline, packet or {}, mark)
        rows_out.append(with_benchmarks(mark, baseline))
        last_ts = mark['ts_ms']
    if baseline is None:
        return {'ok': False, 'reason': 'no_valid_snapshots'}
    write_json(baseline_path, baseline)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix('.jsonl.tmp')
    tmp.write_text(''.join(json.dumps(r, sort_keys=True) + '\n' for r in rows_out))
    os.replace(tmp, out_path)
    return {'ok': True, 'rows': len(rows_out), 'baseline_total_usd': baseline['total_usd'],
            'baseline_ts_ms': baseline['inception_ts_ms'],
            'latest': rows_out[-1] if rows_out else None}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--packet', default='state/latest_market_packet.json')
    ap.add_argument('--baseline', default='state/equity_baseline.json')
    ap.add_argument('--history', default='history/market_snapshots.jsonl')
    ap.add_argument('--out', default='history/equity_curve.jsonl')
    ap.add_argument('--min-interval-seconds', type=int, default=3600)
    ap.add_argument('--backfill', action='store_true',
                    help='rebuild the full curve and baseline from snapshot history')
    ap.add_argument('--print-summary', action='store_true')
    args = ap.parse_args()

    if args.backfill:
        result = backfill(ROOT / args.history, ROOT / args.baseline, ROOT / args.out,
                          args.min_interval_seconds * 1000)
        print(json.dumps(result, sort_keys=True, indent=1 if args.print_summary else None))
        return 0

    packet = load_json(ROOT / args.packet, {})
    mark = compute_mark(packet)
    if mark is None:
        print(json.dumps({'ok': False, 'reason': 'packet_missing_or_incomplete'}))
        return 0

    baseline_path = ROOT / args.baseline
    baseline = load_json(baseline_path, None)
    if not isinstance(baseline, dict) or 'total_usd' not in baseline:
        baseline = {'inception_ts_ms': mark['ts_ms'], 'total_usd': mark['total_usd'],
                    'hype_price_usd': mark['hype_price_usd'], 'sol_balance': mark['sol_balance'],
                    'passive_lp_fees_usd': 0.0, 'passive_lp_last_ts_ms': mark['ts_ms'],
                    'note': 'auto-created at first equity mark; edit only with operator approval'}
        write_json(baseline_path, baseline)
    else:
        baseline = ensure_passive_lp_baseline(baseline, mark)

    baseline = accrue_passive_lp_fees(baseline, packet, mark)
    write_json(baseline_path, baseline)

    row = with_benchmarks(mark, baseline)

    out_path = ROOT / args.out
    rows = []
    if out_path.exists():
        tail = out_path.read_text().splitlines()
        if tail:
            try:
                rows = [json.loads(tail[-1])]
            except Exception:
                rows = []
    last_ts = rows[-1]['ts_ms'] if rows else 0
    appended = False
    if row['ts_ms'] - last_ts >= args.min_interval_seconds * 1000:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open('a') as f:
            f.write(json.dumps(row, sort_keys=True) + '\n')
        appended = True

    if args.print_summary:
        print(json.dumps({'ok': True, 'appended': appended, **row}, sort_keys=True, indent=1))
    else:
        print(json.dumps({'ok': True, 'appended': appended, 'total_usd': row['total_usd'],
                          'pnl_vs_usdc': row['pnl_vs_usdc'], 'pnl_vs_5050': row['pnl_vs_5050']}, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
