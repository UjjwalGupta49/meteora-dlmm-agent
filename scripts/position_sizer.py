#!/usr/bin/env python3
"""Deterministic bounded DLMM position sizer."""
from __future__ import annotations
import argparse, json, statistics, sys, time
from pathlib import Path

try:
    from scripts import posture
except ImportError:  # direct `python3 scripts/position_sizer.py`
    import posture

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MEDIAN_LIFETIME_HOURS = 21.0
FIXED_POSITION_COST_USD = 0.44


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except Exception:
        return default


def posture_view_or_default(policy: dict, view=None) -> dict:
    smoothing = policy.get('posture_smoothing') if isinstance(policy.get('posture_smoothing'), dict) else {}
    default = posture.default_view(smoothing)
    if not isinstance(view, dict):
        return default
    ceiling = _num(view.get('ceiling'))
    if ceiling is None:
        return default
    return {
        'regime': str(view.get('regime') or default['regime']),
        'ceiling': min(max(ceiling, 0.0), 1.0),
        'source': str(view.get('source') or default['source']),
    }


def effective_posture(posture_path: Path, state_path: Path, policy: dict) -> dict:
    smoothing = policy.get('posture_smoothing') if isinstance(policy.get('posture_smoothing'), dict) else {}
    return posture.effective(posture_path, state_path, int(time.time() * 1000), smoothing)


def read_planner_json(value: str):
    if value == '-':
        try:
            return json.loads(sys.stdin.read())
        except Exception:
            return {}
    return load_json(_path(value), {})


def read_jsonl(path: Path):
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
    return rows


def _first_num(*values):
    for value in values:
        n = _num(value)
        if n is not None:
            return n
    return None


def packet_body(row: dict) -> dict:
    return row.get('packet') if isinstance(row.get('packet'), dict) else row


def median_lifetime_hours(path: Path) -> float:
    hours = []
    for row in read_jsonl(path):
        if row.get('status') != 'closed':
            continue
        first, last = row.get('first_seen_ms'), row.get('last_seen_ms')
        if isinstance(first, int) and isinstance(last, int) and last > first:
            hours.append((last - first) / 3_600_000.0)
        else:
            h = _num(row.get('lifetime_hours'))
            if h and h > 0:
                hours.append(h)
    return statistics.median(hours) if hours else DEFAULT_MEDIAN_LIFETIME_HOURS


def planner_rows(planner: dict):
    if isinstance(planner.get('blended_rows'), list) and planner['blended_rows']:
        return planner['blended_rows'], 'blended_rows'
    if isinstance(planner.get('rows'), list):
        return planner['rows'], 'rows'
    windows = planner.get('windows') if isinstance(planner.get('windows'), dict) else {}
    for key in sorted(windows, key=lambda k: (_num(k) is None, _num(k) or str(k))):
        rows = windows.get(key, {}).get('rows') if isinstance(windows.get(key), dict) else None
        if isinstance(rows, list):
            return rows, 'windows'
    return [], 'rows'


def selected_row(planner: dict, side: str):
    rows, source = planner_rows(planner)
    for row in rows:
        if isinstance(row, dict) and row.get('side') == side:
            return row, source
    return {}, source


def usd_basis(row: dict, planner: dict, fallback_usd=None):
    return _first_num(
        row.get('basis_usd'), row.get('planner_usd'), row.get('usd'), row.get('size_usd'),
        row.get('entry_value_usd'), row.get('position_usd'),
        planner.get('basis_usd'), planner.get('planner_usd'), planner.get('usd'),
        planner.get('input_usd'), planner.get('position_usd'), fallback_usd,
    )


def _side_size_curve(planner: dict, side: str):
    curve = planner.get('size_curve') if isinstance(planner.get('size_curve'), dict) else {}
    side_curve = curve.get(side) if isinstance(curve.get(side), dict) else None
    return side_curve


def fee_per_dollar(row: dict, planner: dict, side: str | None = None, fallback_usd=None) -> float:
    side_curve = _side_size_curve(planner, side or row.get('side'))
    points = side_curve.get('points') if isinstance(side_curve, dict) else None
    if isinstance(points, list) and points:
        curve_velocity = _num(points[0].get('velocity_per_dollar')) if isinstance(points[0], dict) else None
        if curve_velocity is not None:
            return max(0.0, curve_velocity)
    direct = _first_num(
        row.get('expected_fee_velocity_per_dollar_per_hour'),
        row.get('fee_velocity_per_dollar_per_hour'),
        row.get('fee_velocity_usd_per_dollar_per_hour'),
        row.get('blended_fee_velocity_per_dollar_per_hour'),
        row.get('expected_fee_velocity_per_dollar'),
    )
    if direct is not None:
        return max(0.0, direct)
    aggregate = _first_num(row.get('blended_fee_velocity_usd_per_hour'), row.get('fee_velocity_usd_per_hour'))
    basis = usd_basis(row, planner, fallback_usd)
    return max(0.0, aggregate / basis) if aggregate is not None and basis and basis > 0 else 0.0


def active_fraction(row: dict) -> float:
    direct = _first_num(row.get('active_fraction'), row.get('blended_active_fraction'))
    if direct is not None:
        return min(max(direct, 0.0), 1.0)
    pct = _num(row.get('active_pct'))
    if pct is None:
        pcts = [_num(v) for k, v in row.items() if k.startswith('active_pct_') and k.endswith('h')]
        pcts = [p for p in pcts if p is not None]
        pct = sum(pcts) / len(pcts) if pcts else 0.0
    return min(max(pct / 100.0, 0.0), 1.0)


def row_hours(row: dict, planner: dict):
    hours = _first_num(row.get('window_hours'), row.get('hours'), planner.get('window_hours'), planner.get('hours'))
    if hours and hours > 0:
        return hours
    windows = planner.get('windows') if isinstance(planner.get('windows'), dict) else {}
    parsed = []
    for key in windows:
        try:
            parsed.append(float(key))
        except (TypeError, ValueError):
            parsed.append(_num(key))
    parsed = [p for p in parsed if p and p > 0]
    return max(parsed) if parsed else None


def il_per_dollar(row: dict, planner: dict, fallback_usd=None) -> float:
    delta = _first_num(row.get('inventory_delta_usd'), row.get('blended_inventory_delta_usd'))
    basis, hours = usd_basis(row, planner, fallback_usd), row_hours(row, planner)
    if delta is None or not basis or basis <= 0 or not hours or hours <= 0:
        return 0.0
    return max(-delta, 0.0) / basis / hours


def max_economic_usd(row: dict, planner: dict, side: str | None = None):
    direct = _num(row.get('max_economic_usd'))
    if direct is not None:
        return max(0.0, direct)
    side_curve = _side_size_curve(planner, side or row.get('side'))
    side_max = _num(side_curve.get('max_economic_usd')) if isinstance(side_curve, dict) else None
    if side_max is not None:
        return max(0.0, side_max)
    planner_direct = _num(planner.get('max_economic_usd'))
    if planner_direct is not None:
        return max(0.0, planner_direct)
    curve = planner.get('size_curve')
    flat_max = _num(curve.get('max_economic_usd')) if isinstance(curve, dict) else None
    if flat_max is not None:
        return max(0.0, flat_max)
    return None


def equity_from_packet(packet: dict) -> dict:
    pkt = packet_body(packet or {})
    derived = pkt.get('derived') or {}
    wallet = derived.get('wallet') or {}
    positions = derived.get('positions') or pkt.get('positions') or []
    price = _first_num(derived.get('hype_price_usd'), derived.get('base_price_usd'))
    usdc = _num(wallet.get('usdc_balance')) or 0.0
    hype = _first_num(wallet.get('hype_balance'), wallet.get('base_balance')) or 0.0
    book = sum(_num(p.get('value_usd')) or 0.0 for p in positions if isinstance(p, dict))
    return {
        'wallet_usdc': usdc,
        'wallet_hype': hype,
        'hype_price_usd': price,
        'open_book_value_usd': book,
        'equity_usd': usdc + (hype * price if price else 0.0) + book,
    }


def vol_fraction(trends: dict) -> float:
    regime = trends.get('volatility_regime_now') if isinstance(trends.get('volatility_regime_now'), dict) else {}
    bps = _first_num(regime.get('current_1h_vol_5m_bps'), trends.get('current_1h_vol_5m_bps')) or 0.0
    return max(0.0, bps / 10_000.0)


def min_bound(bounds: dict):
    available = {k: v for k, v in bounds.items() if v is not None}
    return min(available.items(), key=lambda kv: (kv[1], kv[0]))


def size_position(planner: dict, policy: dict, packet: dict, trends: dict, side: str,
                  median_lifetime_hours: float = DEFAULT_MEDIAN_LIFETIME_HOURS,
                  fallback_usd=None, posture_view=None) -> dict:
    row, source = selected_row(planner, side)
    eq = equity_from_packet(packet)
    fee, active, il = fee_per_dollar(row, planner, side, fallback_usd), active_fraction(row), il_per_dollar(row, planner, fallback_usd)
    edge = fee * active - il
    vol = vol_fraction(trends)
    variance = vol * vol
    kelly_raw = edge / variance if variance > 0 else 0.0
    equity = eq['equity_usd']
    edge_bound = max(0.0, (_num(policy.get('kelly_fraction')) or 0.0) * kelly_raw * equity)
    marginal = max_economic_usd(row, planner, side)
    risk_budget = max(0.0, (_num(policy.get('max_position_fraction_of_equity')) or 0.0) * equity)
    deployment_headroom = max(
        0.0,
        ((_num(policy.get('deployment_max_fraction')) or 0.0) * equity) - eq['open_book_value_usd'],
    )
    posture_ctx = posture_view_or_default(policy, posture_view)
    posture_headroom = max(0.0, (posture_ctx['ceiling'] * equity) - eq['open_book_value_usd'])
    bounds = {
        'edge_bound_usd': edge_bound,
        'marginal_bound_usd': marginal,
        'risk_budget_bound_usd': risk_budget,
        'deployment_headroom_usd': deployment_headroom,
        'posture_headroom_usd': posture_headroom,
    }
    binding, recommended = min_bound(bounds)
    min_position = _num(policy.get('min_position_usd')) or 0.0
    if 0.0 < recommended < min_position:
        recommended, binding = 0.0, 'min_position_usd'
    cost_required = 2.0 * FIXED_POSITION_COST_USD
    lifetime_edge_usd = recommended * edge * median_lifetime_hours
    if recommended > 0 and lifetime_edge_usd < cost_required:
        recommended, binding = 0.0, 'fixed_cost_check'

    reasoning = [
        f"edge bound: {fee:.8f} fee/$/h * {active:.4f} active - {il:.8f} IL/$/h = {edge:.8f}; fractional Kelly => ${edge_bound:.2f}",
        "marginal bound: skipped (planner size_curve.max_economic_usd absent)" if marginal is None else f"marginal bound: max_economic_usd => ${marginal:.2f}",
        f"risk budget bound: max_position_fraction_of_equity => ${risk_budget:.2f}",
        f"deployment headroom: deployment_max_fraction leaves ${deployment_headroom:.2f}",
        f"posture headroom: {posture_ctx['regime']} ceiling {posture_ctx['ceiling']:.2f} leaves ${posture_headroom:.2f} ({posture_ctx['source']})",
        f"fixed cost check: size * edge * median_lifetime_hours = ${lifetime_edge_usd:.2f}; requires >= ${cost_required:.2f}",
    ]
    if recommended == 0.0:
        reasoning.append('edge too thin after floors/costs -- stay flat is the sized decision')

    return {
        'schema_version': 1,
        'side': side,
        'policy_owner': policy.get('owner'),
        'row_source': source,
        'selected_row': row,
        **eq,
        'median_lifetime_hours': median_lifetime_hours,
        'fixed_position_cost_usd': FIXED_POSITION_COST_USD,
        'kelly_fraction': _num(policy.get('kelly_fraction')) or 0.0,
        'max_position_fraction_of_equity': _num(policy.get('max_position_fraction_of_equity')) or 0.0,
        'deployment_max_fraction': _num(policy.get('deployment_max_fraction')) or 0.0,
        'posture': posture_ctx,
        'min_position_usd': _num(policy.get('min_position_usd')) or 0.0,
        'marginal_hurdle': _num(policy.get('marginal_hurdle')),
        'expected_fee_velocity_per_dollar_per_hour': fee,
        'active_fraction': active,
        'inventory_delta_usd': _first_num(row.get('inventory_delta_usd'), row.get('blended_inventory_delta_usd')),
        'window_hours': row_hours(row, planner),
        'il_per_dollar_per_hour': il,
        'edge_per_dollar_per_hour': edge,
        'vol_1h_fraction': vol,
        'variance_proxy': variance,
        'kelly_raw_fraction': kelly_raw,
        **bounds,
        'binding_constraint': binding,
        'recommended_usd': recommended,
        'reasoning': reasoning,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--planner-json', required=True)
    ap.add_argument('--side', required=True, choices=('two_sided', 'one_sided_usdc', 'one_sided_hype'))
    ap.add_argument('--usd', type=float, default=None, help='the --usd value the planner was invoked with')
    ap.add_argument('--policy', default='config/risk_policy.json')
    ap.add_argument('--packet', default='state/latest_market_packet.json')
    ap.add_argument('--trends', default='research/market_trends.json')
    ap.add_argument('--posture', default='research/market_posture.json')
    ap.add_argument('--posture-state', default='state/posture_smoother.json')
    args = ap.parse_args()
    policy = load_json(_path(args.policy), {})
    result = size_position(
        read_planner_json(args.planner_json),
        policy,
        load_json(_path(args.packet), {}),
        load_json(_path(args.trends), {}),
        args.side,
        median_lifetime_hours(ROOT / 'history/position_ledger.jsonl'),
        fallback_usd=args.usd,
        posture_view=effective_posture(_path(args.posture), _path(args.posture_state), policy),
    )
    result.update({
        'planner_json_path': args.planner_json,
        'policy_path': args.policy,
        'packet_path': args.packet,
        'trends_path': args.trends,
        'posture_path': args.posture,
        'posture_state_path': args.posture_state,
    })
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
