#!/usr/bin/env python3
"""Validate simulated closed-position fees against the position ledger."""
from __future__ import annotations
import argparse, json, statistics
from pathlib import Path

try:
    from simulator import simulate_position, ticks_from_features
except ImportError:
    from sim.simulator import simulate_position, ticks_from_features

ROOT = Path(__file__).resolve().parents[1]


def read_jsonl(path: Path):
    if not path.exists():
        return []
    rows = []
    with path.open() as f:
        for line in f:
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    return rows


def first_position_snapshot(features_path: Path, position: str, start_ms: int, end_ms: int):
    with features_path.open() as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            packet = row.get('packet') if isinstance(row.get('packet'), dict) else row
            ts = packet.get('ts_ms')
            if not isinstance(ts, int) or ts < start_ms or ts > end_ms:
                continue
            derived = packet.get('derived') or {}
            price = derived.get('hype_price_usd') or derived.get('base_price_usd')
            if not isinstance(price, (int, float)) or price <= 0:
                continue
            for p in derived.get('positions') or []:
                if p.get('position') == position:
                    return ts, float(price), p
    return None


def price_at_bin(price: float, active_bin_id: int, bin_id: int, bin_step: float) -> float:
    return price * (1.0 + bin_step / 10000.0) ** (bin_id - active_bin_id)


def position_range_from_snapshot(snapshot, bin_step: float):
    _, price, pos = snapshot
    lower = pos.get('lowerBinId')
    upper = pos.get('upperBinId')
    active = pos.get('activeBinId')
    if not all(isinstance(v, int) for v in (lower, upper, active)) or price <= 0:
        return None
    return (
        price_at_bin(price, active, lower, bin_step),
        price_at_bin(price, active, upper, bin_step),
    )


def position_width_from_snapshot(snapshot):
    _, _, pos = snapshot
    lower = pos.get('lowerBinId')
    upper = pos.get('upperBinId')
    if not all(isinstance(v, int) for v in (lower, upper)) or upper < lower:
        return None
    return upper - lower + 1


def usable_closed_rows(ledger):
    for row in ledger:
        if row.get('status') != 'closed':
            continue
        start = row.get('first_seen_ms') or row.get('entry_ts_ms')
        end = row.get('last_seen_ms') or row.get('exit_ts_ms')
        if not isinstance(start, int) or not isinstance(end, int) or end <= start:
            continue
        if not row.get('position') or not isinstance(row.get('entry_value_usd'), (int, float)):
            continue
        if row.get('side_at_entry') not in ('two_sided', 'one_sided_usdc', 'one_sided_hype'):
            continue
        yield row, start, end


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--ledger', default='history/position_ledger.jsonl')
    ap.add_argument('--features', default='history/features.jsonl')
    ap.add_argument('--pool-tvl', type=float, default=1_000_000.0,
                    help='constant TVL fallback when feature rows omit pool_tvl_usd')
    ap.add_argument('--bin-step', type=float, default=20.0,
                    help='DLMM bin step in bps; default 20 for ANCx')
    ap.add_argument('--cost-per-op-usd', type=float, default=0.15)
    args = ap.parse_args()

    ledger_path = ROOT / args.ledger
    features_path = ROOT / args.features
    results = []
    skipped = []
    ratios = []

    for row, start, end in usable_closed_rows(read_jsonl(ledger_path)):
        snap = first_position_snapshot(features_path, row['position'], start, end)
        rng = position_range_from_snapshot(snap, args.bin_step) if snap else None
        if not rng:
            skipped.append({'position': row.get('position'), 'reason': 'missing_bin_snapshot'})
            continue
        width_bins = position_width_from_snapshot(snap)
        ticks = []
        for t in ticks_from_features(features_path, start, end, position=row['position'], pool=row.get('pool')):
            if not t.get('pool_tvl_usd'):
                t = dict(t)
                t['pool_tvl_usd'] = args.pool_tvl
            ticks.append(t)
        sim = simulate_position(ticks, start, row['entry_value_usd'], row['side_at_entry'],
                                rng[0], rng[1], exit_ts_ms=end,
                                cost_per_op_usd=args.cost_per_op_usd,
                                width_bins=width_bins)
        observed = float(row.get('fees_observed_usd') or 0.0)
        ratio = sim['fees_usd'] / observed if observed > 0 else None
        if ratio is not None:
            ratios.append(ratio)
        results.append({
            'position': row['position'],
            'entry_ts_ms': start,
            'exit_ts_ms': end,
            'side': row['side_at_entry'],
            'lower_price': round(rng[0], 8),
            'upper_price': round(rng[1], 8),
            'simulated_fees_usd': sim['fees_usd'],
            'fees_observed_usd': round(observed, 6),
            'fee_ratio': round(ratio, 6) if ratio is not None else None,
            'hours_in_range': sim['hours_in_range'],
            'hours_total': sim['hours_total'],
            'ticks_used': sim['ticks_used'],
            'simulated_exit_value_usd': sim['exit_value_usd'],
            'simulated_pnl_usd': sim['pnl_usd'],
        })

    print(json.dumps({
        'ok': True,
        'positions': results,
        'skipped': skipped,
        'aggregate': {
            'positions_compared': len(results),
            'median_fee_ratio': round(statistics.median(ratios), 6) if ratios else None,
        },
    }, sort_keys=True, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
