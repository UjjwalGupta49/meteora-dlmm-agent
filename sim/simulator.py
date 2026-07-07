#!/usr/bin/env python3
"""Deterministic DLMM position micro-simulator.

Simplifications, all deliberate:
- Price path and pool fee velocity come only from recorded feature rows; this
  module never interpolates prices, fabricates missing ticks, or calls live
  market data.
- Each tick's market state applies until the next recorded tick. Fee accrual
  uses active-bin depth share when width_bins and active_bin_depth_usd exist,
  otherwise pool_fee_velocity_usd_per_hour * (position_value / pool_tvl) *
  dt_hours, and only when the tick price is inside the position's price range.
  If a tick carries active=False/True from a recorded real position, fees also
  require active=True; ticks without that field fall back to the price-range
  check alone for counterfactual positions. In this micro-sim, position_value
  for fee share is the deployed entry_value_usd, matching the passive LP
  benchmark's fee physics.
- pool_tvl_usd is expected on each pre-extracted tick. The ledger validator can
  fill a constant --pool-tvl when feature rows do not carry TVL.
- Inventory marks are deterministic proxies, not DLMM accounting: two_sided
  uses the same constant-product IL family as scripts/equity_mark.py, but with
  the position range as the clamp. one_sided_usdc is a simple USDC-to-HYPE
  blend through the range; one_sided_hype mirrors it.
- Trading cost is a single fixed cost_per_op_usd deducted from simulated PnL.
"""
from __future__ import annotations
import json, math
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _price_in_range(price: float, lower_price: float, upper_price: float) -> bool:
    return lower_price <= price <= upper_price


def shape_weights(shape: str, n_bins: int) -> list[float]:
    """Per-bin liquidity weights summing to 1.0.

    Approximations of Meteora SDK deposit shapes (Spot/Curve/BidAsk), not exact
    replicas. Curve peaks at center and is non-increasing outward; bid_ask is the
    inverse (non-decreasing from center).
    """
    if n_bins <= 0:
        return []
    if shape == 'spot':
        w = 1.0 / n_bins
        return [w] * n_bins
    c = (n_bins - 1) / 2.0
    denom = c + 0.5
    if shape == 'curve':
        raw = [max(0.0, 1.0 - abs(i - c) / denom) for i in range(n_bins)]
    elif shape == 'bid_ask':
        raw = [abs(i - c) / denom + 0.05 for i in range(n_bins)]
    else:
        raise ValueError(f'unknown shape: {shape}')
    total = sum(raw)
    return [r / total for r in raw]


def _active_bin_index(price: float, lower_price: float, upper_price: float, n_bins: int) -> int:
    if upper_price <= lower_price:
        return 0
    frac = (price - lower_price) / (upper_price - lower_price)
    return min(n_bins - 1, max(0, int(frac * (n_bins - 1) + 0.5)))


def _two_sided_value(entry_value_usd: float, r: float, low_r: float, high_r: float) -> float:
    if r < low_r:
        boundary = entry_value_usd * (2.0 * math.sqrt(low_r)) / (1.0 + low_r)
        return boundary * r / low_r
    if r > high_r:
        return entry_value_usd * (2.0 * math.sqrt(high_r)) / (1.0 + high_r)
    return entry_value_usd * (2.0 * math.sqrt(r)) / (1.0 + r)


def _one_sided_usdc_value(entry_value_usd: float, r: float, low_r: float, high_r: float) -> float:
    if r >= high_r:
        return entry_value_usd
    if r <= low_r:
        return entry_value_usd * r / low_r
    depth = (high_r - r) / (high_r - low_r)
    usdc_value = entry_value_usd * (1.0 - depth)
    hype_value = entry_value_usd * depth * r / low_r
    return usdc_value + hype_value


def _one_sided_hype_value(entry_value_usd: float, r: float, low_r: float, high_r: float) -> float:
    if r <= low_r:
        return entry_value_usd * r
    if r >= high_r:
        return entry_value_usd * high_r
    depth = (r - low_r) / (high_r - low_r)
    hype_value = entry_value_usd * (1.0 - depth) * r
    usdc_value = entry_value_usd * depth * high_r
    return hype_value + usdc_value


def _inventory_value(entry_value_usd: float, side: str, entry_price: float,
                     price: float, lower_price: float, upper_price: float) -> float:
    r = price / entry_price
    low_r = lower_price / entry_price
    high_r = upper_price / entry_price
    if side == 'two_sided':
        return _two_sided_value(entry_value_usd, r, low_r, high_r)
    if side == 'one_sided_usdc':
        return _one_sided_usdc_value(entry_value_usd, r, low_r, high_r)
    if side == 'one_sided_hype':
        return _one_sided_hype_value(entry_value_usd, r, low_r, high_r)
    return entry_value_usd * r


def _clean_ticks(ticks: Iterable[dict], entry_ts_ms: int, exit_ts_ms: int | None) -> list[dict]:
    out = []
    for t in ticks:
        ts = t.get('ts_ms')
        price = _num(t.get('price'))
        if not isinstance(ts, int) or price is None or price <= 0:
            continue
        if ts < entry_ts_ms:
            continue
        if exit_ts_ms is not None and ts > exit_ts_ms:
            continue
        cleaned = {
            'ts_ms': ts,
            'price': price,
            'fee_velocity_usd_per_hour': _num(t.get('fee_velocity_usd_per_hour')) or 0.0,
            'pool_tvl_usd': _num(t.get('pool_tvl_usd')),
            'active_bin_depth_usd': _num(t.get('active_bin_depth_usd')),
        }
        if 'active' in t:
            cleaned['active'] = bool(t.get('active'))
        out.append(cleaned)
    return sorted(out, key=lambda r: r['ts_ms'])


def simulate_position(ticks, entry_ts_ms, entry_value_usd, side, lower_price, upper_price,
                      exit_ts_ms=None, cost_per_op_usd=0.15, width_bins=None,
                      shape: str = 'spot') -> dict:
    usable = _clean_ticks(ticks, entry_ts_ms, exit_ts_ms)
    entry_value_usd = float(entry_value_usd)
    lower_price = float(lower_price)
    upper_price = float(upper_price)
    cost_per_op_usd = float(cost_per_op_usd)
    width_bins = width_bins if isinstance(width_bins, int) and not isinstance(width_bins, bool) and width_bins > 0 else None
    if entry_value_usd <= 0 or lower_price <= 0 or upper_price <= lower_price or not usable:
        return {'fees_usd': 0.0, 'exit_value_usd': 0.0, 'pnl_usd': round(-cost_per_op_usd, 4),
                'hours_in_range': 0.0, 'hours_total': 0.0, 'ticks_used': 0,
                'fee_model_bin_ticks': 0, 'fee_model_tvl_ticks': 0}

    entry_price = usable[0]['price']
    fees = 0.0
    fee_model_bin_ticks = 0
    fee_model_tvl_ticks = 0
    hours_in_range = 0.0
    hours_total = 0.0
    end_ts = exit_ts_ms
    weights = shape_weights(shape, width_bins) if (width_bins and shape != 'spot') else None

    for prev, cur in zip(usable, usable[1:]):
        interval_end = cur['ts_ms'] if end_ts is None else min(cur['ts_ms'], end_ts)
        dt_ms = interval_end - prev['ts_ms']
        if dt_ms <= 0:
            continue
        dt_hours = dt_ms / 3_600_000.0
        hours_total += dt_hours
        in_range = _price_in_range(prev['price'], lower_price, upper_price)
        active = bool(prev.get('active')) if 'active' in prev else True
        if in_range:
            hours_in_range += dt_hours
        if in_range and active:
            fee_vel = prev['fee_velocity_usd_per_hour']
            depth = prev.get('active_bin_depth_usd')
            if width_bins and depth and depth > 0 and fee_vel > 0:
                if weights is None:
                    pos_per_bin = entry_value_usd / width_bins
                else:
                    bin_idx = _active_bin_index(prev['price'], lower_price, upper_price, width_bins)
                    pos_per_bin = entry_value_usd * weights[bin_idx]
                fees += fee_vel * (pos_per_bin / (depth + pos_per_bin)) * dt_hours
                fee_model_bin_ticks += 1
            else:
                tvl = prev.get('pool_tvl_usd')
                if tvl and tvl > 0 and fee_vel > 0:
                    fees += fee_vel * (entry_value_usd / tvl) * dt_hours
                    fee_model_tvl_ticks += 1

    exit_price = usable[-1]['price']
    exit_value = _inventory_value(entry_value_usd, side, entry_price, exit_price,
                                  lower_price, upper_price)
    pnl = exit_value + fees - entry_value_usd - cost_per_op_usd
    return {
        'fees_usd': round(fees, 6),
        'exit_value_usd': round(exit_value, 6),
        'pnl_usd': round(pnl, 6),
        'hours_in_range': round(hours_in_range, 6),
        'hours_total': round(hours_total, 6),
        'ticks_used': len(usable),
        'fee_model_bin_ticks': fee_model_bin_ticks,
        'fee_model_tvl_ticks': fee_model_tvl_ticks,
    }


def _pool_tvl_from_derived(derived: dict):
    tvl = _num(derived.get('pool_tvl_usd') or derived.get('tvl_usd'))
    if tvl:
        return tvl
    pools = derived.get('pools') or []
    vals = [_num(p.get('tvl_usd')) for p in pools if isinstance(p, dict)]
    vals = [v for v in vals if v and v > 0]
    return max(vals) if vals else None


def _pool_from_derived(derived: dict, pool: str | None):
    if not pool:
        return None
    for p in derived.get('pools') or []:
        if isinstance(p, dict) and p.get('pool') == pool:
            return p
    return None


def ticks_from_features(features_path, start_ms, end_ms, position=None, pool=None):
    path = Path(features_path)
    with path.open() as f:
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
            pools = [p for p in (derived.get('pools') or []) if isinstance(p, dict)]
            pool_row = _pool_from_derived(derived, pool)
            if pool and pools and pool_row is None:
                continue
            fee = derived.get('fee_generation') or {}
            price = _num(derived.get('hype_price_usd') or derived.get('base_price_usd') or row.get('price'))
            pool_fee_vel = _num((pool_row or {}).get('fee_velocity_usd_per_hour'))
            fee_vel = pool_fee_vel if pool_fee_vel is not None else _num(fee.get('fee_velocity_usd_per_hour') or row.get('fee_velocity_usd_per_hour'))
            if price is None or fee_vel is None:
                continue
            pool_tvl = _num((pool_row or {}).get('tvl_usd') or (pool_row or {}).get('pool_tvl_usd'))
            active_bin_depth = _num((pool_row or {}).get('active_bin_depth_usd'))
            tick = {
                'ts_ms': ts,
                'price': price,
                'fee_velocity_usd_per_hour': fee_vel,
                'pool_tvl_usd': pool_tvl or _num(row.get('pool_tvl_usd')) or _pool_tvl_from_derived(derived),
                'active_bin_depth_usd': active_bin_depth,
            }
            if position:
                for p in derived.get('positions') or []:
                    if isinstance(p, dict) and p.get('position') == position:
                        if 'activeBinHasPositionLiquidity' in p:
                            tick['active'] = bool(p.get('activeBinHasPositionLiquidity'))
                        break
            yield tick
