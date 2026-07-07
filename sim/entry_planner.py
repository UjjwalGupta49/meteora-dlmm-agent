#!/usr/bin/env python3
"""Sweep counterfactual DLMM entry shapes over recent feature ticks."""
from __future__ import annotations
import argparse, json
from pathlib import Path

try:
    from simulator import simulate_position, ticks_from_features
except ImportError:
    from sim.simulator import simulate_position, ticks_from_features

ROOT = Path(__file__).resolve().parents[1]
SIDES = ('two_sided', 'one_sided_usdc', 'one_sided_hype')
MIN_TICKS = 12
HOW_TO_USE = (
    "Use the chosen row as a recent-past replay forecast and journal its "
    "fee_velocity_usd_per_hour as prediction_check for the entry. "
    "Cross-pool comparisons must compare rows at equal price_range_pct "
    "— never equal radius across different bin steps. "
    "Rows are replay forecasts only — large width_bins (especially on small bin-step pools) may exceed the on-chain per-position width cap; the executor simulation is the arbiter (InvalidPositionWidth/InvalidRealloc), and a rejection at one width says nothing about narrower widths. "
    "Fee share is concentration-aware where bin-depth history exists (see fee_model_coverage_pct per row); rows with low coverage fall back to pool-TVL share physics, which understates concentrated positions — prefer comparisons where coverage is high. "
    "With --hours as a comma list, blended_rows joins windows at equal (side, price_range_pct) and ranks by blended net — the top on-chain-feasible blended row is the default entry shape; deviations need a journaled reason. "
    "size_curve (with --usd-sweep) shows how the marginal dollar's fee yield decays against active-bin depth at the side's best shape; max_economic_usd is the largest swept size whose marginal yield still clears --marginal-hurdle of the first-dollar yield — sizes beyond it buy fee dilution, not fees."
)


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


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


def _packet(row: dict) -> dict:
    return row.get('packet') if isinstance(row.get('packet'), dict) else row


def _ts(row: dict):
    ts = _packet(row).get('ts_ms')
    return ts if isinstance(ts, int) else None


def latest_window(features_path: Path, hours: float, pool: str):
    rows = read_jsonl(features_path)
    timestamps = [ts for ts in (_ts(r) for r in rows) if isinstance(ts, int)]
    if not timestamps:
        return [], None, None, 20.0
    end_ms = max(timestamps)
    start_ms = end_ms - int(float(hours) * 3_600_000)
    return (
        list(ticks_from_features(features_path, start_ms, end_ms, pool=pool)),
        start_ms,
        end_ms,
        pool_bin_step(rows, pool),
    )


def pool_bin_step(rows, pool: str) -> float:
    for row in reversed(rows):
        derived = (_packet(row).get('derived') or {})
        for p in derived.get('pools') or []:
            if not isinstance(p, dict) or p.get('pool') != pool:
                continue
            step = _num(p.get('binStep') or p.get('bin_step'))
            if step and step > 0:
                return step
    return 20.0


def _usable_ticks(ticks):
    out = []
    for t in ticks:
        ts = t.get('ts_ms')
        price = _num(t.get('price'))
        if isinstance(ts, int) and price and price > 0:
            out.append(dict(t, price=price))
    return sorted(out, key=lambda t: t['ts_ms'])


def _range_for(side: str, entry_price: float, radius: int, bin_step: float):
    step = 1.0 + float(bin_step) / 10000.0
    if radius <= 0 or step <= 1.0:
        return None
    factor = step ** radius
    if side == 'two_sided':
        return entry_price / factor, entry_price * factor
    if side == 'one_sided_usdc':
        return entry_price / factor, entry_price / step
    if side == 'one_sided_hype':
        return entry_price * step, entry_price * factor
    return None


def _width_bins_for(side: str, radius: int) -> int:
    return 2 * radius + 1 if side == 'two_sided' else radius


VALID_SHAPES = ('spot', 'curve', 'bid_ask')


def parse_shapes(value: str):
    shapes = [s.strip() for s in value.split(',') if s.strip()]
    invalid = [s for s in shapes if s not in VALID_SHAPES]
    if invalid:
        raise SystemExit(f"invalid --shapes value(s): {','.join(invalid)}; valid: {','.join(VALID_SHAPES)}")
    return shapes


def plan(ticks, usd, radii, bin_step, window_hours=None, shapes=('spot',)):
    usable = _usable_ticks(ticks)
    if len(usable) < MIN_TICKS:
        return {'ok': False, 'reason': 'insufficient_ticks'}
    if not any((_num(t.get('pool_tvl_usd')) or 0.0) > 0 for t in usable):
        return {'ok': False, 'reason': 'no_pool_tvl_in_window'}
    entry_ts = usable[0]['ts_ms']
    exit_ts = usable[-1]['ts_ms']
    entry_price = usable[0]['price']
    span_hours = max((exit_ts - entry_ts) / 3_600_000.0, 0.0)
    velocity_hours = float(window_hours) if window_hours else span_hours
    rows = []
    for shape in shapes:
        for radius in radii:
            radius = int(radius)
            for side in SIDES:
                rng = _range_for(side, entry_price, radius, bin_step)
                if not rng:
                    continue
                width_bins = _width_bins_for(side, radius)
                sim = simulate_position(
                    usable, entry_ts, float(usd), side, rng[0], rng[1],
                    exit_ts_ms=exit_ts, cost_per_op_usd=0.0, width_bins=width_bins,
                    shape=shape,
                )
                inventory_delta = sim['exit_value_usd'] - float(usd)
                net = inventory_delta + sim['fees_usd']
                active_pct = (sim['hours_in_range'] / sim['hours_total'] * 100.0) if sim['hours_total'] else 0.0
                fee_model_ticks = sim['fee_model_bin_ticks'] + sim['fee_model_tvl_ticks']
                rows.append({
                    'side': side,
                    'radius': radius,
                    'width_bins': width_bins,
                    'price_range_pct': round(radius * float(bin_step) / 100.0, 4),
                    'shape': shape,
                    'fees_usd': sim['fees_usd'],
                    'inventory_delta_usd': round(inventory_delta, 6),
                    'net_usd': round(net, 6),
                    'active_pct': round(active_pct, 6),
                    'fee_model_coverage_pct': round(sim['fee_model_bin_ticks'] / fee_model_ticks * 100.0, 1) if fee_model_ticks else 0.0,
                    'fee_velocity_usd_per_hour': round(sim['fees_usd'] / velocity_hours, 6) if velocity_hours > 0 else 0.0,
                })
    rows.sort(key=lambda r: r['net_usd'], reverse=True)
    return {'ticks': len(usable), 'rows': rows}


def parse_radii(value: str):
    return [int(x) for x in value.split(',') if x.strip()]


def parse_range_pcts(value: str):
    return [float(x) for x in value.split(',') if x.strip()]


def parse_usd_sweep(value: str):
    try:
        sizes = [float(x) for x in value.split(',') if x.strip()]
    except ValueError:
        raise ValueError('--usd-sweep must be a comma list of positive numbers')
    if not sizes or any(size <= 0 for size in sizes):
        raise ValueError('--usd-sweep must be a comma list of positive numbers')
    return sorted(set(sizes))


def radii_for_range_pcts(pcts, bin_step):
    radii = [max(1, round(float(pct) * 100.0 / float(bin_step))) for pct in pcts]
    return list(dict.fromkeys(radii))


def blend_rows(window_rows):
    rows_by_window = {}
    common_keys = None
    for window, rows in window_rows.items():
        by_key = {}
        for row in rows:
            key = (row.get('side'), row.get('price_range_pct'), row.get('shape', 'spot'))
            if key[0] is None or key[1] is None:
                continue
            by_key[key] = row
        rows_by_window[window] = by_key
        keys = set(by_key)
        common_keys = keys if common_keys is None else common_keys & keys
    out = []
    for key in common_keys or set():
        joined = [rows_by_window[window][key] for window in window_rows]
        first = joined[0]
        row = {
            'side': first['side'],
            'radius': first['radius'],
            'width_bins': first['width_bins'],
            'price_range_pct': first['price_range_pct'],
            'shape': first.get('shape', 'spot'),
            'blended_fee_velocity_usd_per_hour': round(
                sum(r['fee_velocity_usd_per_hour'] for r in joined) / len(joined), 6,
            ),
            'blended_net_usd': round(sum(r['net_usd'] for r in joined) / len(joined), 6),
            'fee_model_coverage_pct': min(r['fee_model_coverage_pct'] for r in joined),
        }
        for window, source in zip(window_rows, joined):
            row[f'fee_velocity_usd_per_hour_{window}h'] = source['fee_velocity_usd_per_hour']
            row[f'active_pct_{window}h'] = source['active_pct']
        out.append(row)
    out.sort(key=lambda r: (-r['blended_net_usd'], r['side'], r['price_range_pct']))
    return out


def _shape_fee_velocity(ticks, usd, side, radius, bin_step, window_hours=None, shape='spot'):
    usable = _usable_ticks(ticks)
    if len(usable) < MIN_TICKS:
        return 0.0
    entry_ts = usable[0]['ts_ms']
    exit_ts = usable[-1]['ts_ms']
    entry_price = usable[0]['price']
    rng = _range_for(side, entry_price, int(radius), bin_step)
    if not rng:
        return 0.0
    span_hours = max((exit_ts - entry_ts) / 3_600_000.0, 0.0)
    velocity_hours = float(window_hours) if window_hours else span_hours
    if velocity_hours <= 0:
        return 0.0
    sim = simulate_position(
        usable, entry_ts, float(usd), side, rng[0], rng[1],
        exit_ts_ms=exit_ts, cost_per_op_usd=0.0, width_bins=_width_bins_for(side, int(radius)),
        shape=shape,
    )
    return round(sim['fees_usd'] / velocity_hours, 6)


def _top_rows_by_side(rows, rank_key):
    out = {}
    for row in rows:
        side = row.get('side')
        if side is None:
            continue
        if side not in out or row.get(rank_key, float('-inf')) > out[side].get(rank_key, float('-inf')):
            out[side] = row
    return out


def _size_curve_points(usd_sweep, velocities):
    points = []
    prev_usd = None
    prev_velocity = None
    for usd, velocity in zip(usd_sweep, velocities):
        velocity_per_dollar = round(velocity / usd, 12)
        if prev_usd is None:
            marginal = velocity_per_dollar
        else:
            marginal = round((velocity - prev_velocity) / (usd - prev_usd), 12)
        points.append({
            'usd': usd,
            'fee_velocity_usd_per_hour': velocity,
            'velocity_per_dollar': velocity_per_dollar,
            'marginal_velocity_per_dollar': marginal,
        })
        prev_usd = usd
        prev_velocity = velocity
    return points


def _max_economic_usd(points, marginal_hurdle):
    threshold = float(marginal_hurdle) * points[0]['velocity_per_dollar']
    passing = [p['usd'] for p in points if p['marginal_velocity_per_dollar'] >= threshold]
    return max(passing) if passing else points[0]['usd']


def size_curve_for_rows(rows, rank_key, window_specs, usd_sweep, marginal_hurdle):
    curves = {}
    for side, row in _top_rows_by_side(rows, rank_key).items():
        radius = int(row['radius'])
        liquidity_shape = row.get('shape', 'spot')
        velocities = []
        for usd in usd_sweep:
            per_window = [
                _shape_fee_velocity(spec['ticks'], usd, side, radius, spec['bin_step'], spec['hours'], liquidity_shape)
                for spec in window_specs
            ]
            velocities.append(round(sum(per_window) / len(per_window), 6) if per_window else 0.0)
        points = _size_curve_points(usd_sweep, velocities)
        curves[side] = {
            'shape': {
                'radius': radius,
                'price_range_pct': row['price_range_pct'],
                'width_bins': row['width_bins'],
            },
            'points': points,
            'max_economic_usd': _max_economic_usd(points, marginal_hurdle),
        }
    return curves


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pool', required=True)
    ap.add_argument('--usd', type=float, required=True)
    ap.add_argument('--hours', default=24)
    ap.add_argument('--radii')
    ap.add_argument('--range-pcts', default='1.2,2.4,3.6,4.8,6.0')
    ap.add_argument('--usd-sweep')
    ap.add_argument('--marginal-hurdle', type=float, default=0.5)
    ap.add_argument('--shapes', default='spot')
    ap.add_argument('--features', default='history/features.jsonl')
    args = ap.parse_args()
    shapes = parse_shapes(args.shapes)

    hour_tokens = [h.strip() for h in str(args.hours).split(',') if h.strip()]
    try:
        parsed_hours = [float(h) for h in hour_tokens]
    except ValueError:
        ap.error('--hours must be a number or comma list of numbers')
    if not parsed_hours:
        ap.error('--hours must be a number or comma list of numbers')
    usd_sweep = None
    if args.usd_sweep is not None:
        try:
            usd_sweep = parse_usd_sweep(args.usd_sweep)
        except ValueError as exc:
            ap.error(str(exc))

    if len(parsed_hours) == 1:
        hours = args.hours if not isinstance(args.hours, str) else parsed_hours[0]
        ticks, _, _, bin_step = latest_window(ROOT / args.features, hours, args.pool)
        radii = (
            parse_radii(args.radii)
            if args.radii is not None
            else radii_for_range_pcts(parse_range_pcts(args.range_pcts), bin_step)
        )
        result = plan(ticks, args.usd, radii, bin_step, window_hours=hours, shapes=shapes)
        if result.get('ok') is False:
            print(json.dumps(result, sort_keys=True))
            return 0
        payload = {
            'pool': args.pool,
            'window_hours': hours,
            'ticks': result['ticks'],
            'rows': result['rows'],
            'how_to_use': HOW_TO_USE,
        }
        if usd_sweep is not None:
            payload['size_curve'] = size_curve_for_rows(
                result['rows'], 'net_usd',
                [{'ticks': ticks, 'bin_step': bin_step, 'hours': hours}],
                usd_sweep, args.marginal_hurdle,
            )
        print(json.dumps(payload, sort_keys=True))
        return 0

    features_path = ROOT / args.features
    windows = {}
    window_rows = {}
    window_specs = []
    radii = parse_radii(args.radii) if args.radii is not None else None
    for label, hours in zip(hour_tokens, parsed_hours):
        ticks, _, _, bin_step = latest_window(features_path, hours, args.pool)
        if radii is None:
            radii = radii_for_range_pcts(parse_range_pcts(args.range_pcts), bin_step)
        result = plan(ticks, args.usd, radii, bin_step, window_hours=hours, shapes=shapes)
        windows[label] = result
        window_rows[label] = result.get('rows', [])
        window_specs.append({'ticks': ticks, 'bin_step': bin_step, 'hours': hours})
    blended = blend_rows(window_rows)
    payload = {
        'pool': args.pool,
        'windows': windows,
        'blended_rows': blended,
        'how_to_use': HOW_TO_USE,
    }
    if usd_sweep is not None:
        payload['size_curve'] = size_curve_for_rows(
            blended, 'blended_net_usd', window_specs, usd_sweep, args.marginal_hurdle,
        )
    print(json.dumps(payload, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
