#!/usr/bin/env python3
"""Market trends research tool: the agent's telescope over its own history.

Summarizes history/market_snapshots.jsonl into research/market_trends.json so
LLM profiles can research price, fee, volatility, and volume trends without
parsing thousands of raw snapshots. Deterministic, local, no LLM, no network.

Per horizon (1h/6h/24h/72h/all): price return, high/low, realized volatility
(stdev of 5m returns), average and trend of pool fee velocity, average volume
growth, average source disagreement.

Extras that answer real LP questions:
- fee_by_utc_hour: which hours of the day actually generate fees (LP timing).
- volatility_regime_now: current 1h realized vol as a percentile of the 72h
  distribution — "is now calm or wild by recent standards?"
- suggested_bin_radius: heuristic mapping from the current vol regime to the
  candidate radius range in the strategy registry. Evidence, not a rule.
"""
from __future__ import annotations
import argparse, json, math, os, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HORIZONS_HOURS = (1, 6, 24, 72)
TREND_UP_RET_6H_PCT = 1.0
TREND_UP_RET_24H_PCT = 2.0
TREND_DOWN_RET_6H_PCT = -1.0
TREND_DOWN_RET_24H_PCT = -2.0


def read_snapshots(path: Path):
    rows = []
    if not path.exists():
        return rows
    lines = path.open()
    for line in lines:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        pkt = row.get('packet') if isinstance(row.get('packet'), dict) else row
        ts = pkt.get('ts_ms') if isinstance(pkt, dict) else None
        if not isinstance(ts, int) or ts <= 0:
            continue
        d = pkt.get('derived') or {}
        m = d.get('market') or {}
        fee = d.get('fee_generation') or {}
        returns = m.get('price_returns_bps') or {}
        rows.append({
            'ts_ms': ts,
            'price': d.get('hype_price_usd'),
            'ret_5m_bps': returns.get('5m'),
            'fee_velocity': fee.get('fee_velocity_usd_per_hour'),
            'position_fee_velocity': fee.get('position_fee_velocity_usd_per_hour'),
            'volume_growth_ratio': m.get('volume_growth_ratio'),
            'disagreement_bps': d.get('price_source_disagreement_bps'),
            'rsi': (m.get('rsi') or {}).get('current'),
        })
    rows.sort(key=lambda r: r['ts_ms'])
    return rows


def nums(rows, key):
    return [r[key] for r in rows if isinstance(r.get(key), (int, float))]


def mean(vals):
    return sum(vals) / len(vals) if vals else None


def stdev(vals):
    if len(vals) < 2:
        return None
    mu = mean(vals)
    return math.sqrt(sum((v - mu) ** 2 for v in vals) / (len(vals) - 1))


def trend_ratio(vals):
    """Last-third average / first-third average — rough 'is it rising?' signal."""
    if len(vals) < 6:
        return None
    third = len(vals) // 3
    first, last = mean(vals[:third]), mean(vals[-third:])
    if first is None or last is None or abs(first) < 1e-9:
        return None
    return round(last / first, 3)


def window_summary(rows):
    prices = nums(rows, 'price')
    rets = nums(rows, 'ret_5m_bps')
    fees = nums(rows, 'fee_velocity')
    path_length = sum(abs(r) for r in rets)
    trend_efficiency = None if not rets else (round(abs(sum(rets)) / path_length, 3) if path_length else 0.0)
    out = {
        'snapshots': len(rows),
        'price_first': round(prices[0], 6) if prices else None,
        'price_last': round(prices[-1], 6) if prices else None,
        'price_return_pct': round(100.0 * (prices[-1] / prices[0] - 1.0), 3) if len(prices) >= 2 and prices[0] else None,
        'price_high': round(max(prices), 6) if prices else None,
        'price_low': round(min(prices), 6) if prices else None,
        'realized_vol_5m_bps': round(stdev(rets), 2) if len(rets) >= 2 else None,
        'avg_abs_ret_5m_bps': round(mean([abs(r) for r in rets]), 2) if rets else None,
        'trend_efficiency': trend_efficiency,
        'fee_velocity_avg': round(mean(fees), 2) if fees else None,
        'fee_velocity_trend_ratio': trend_ratio(fees),
        'volume_growth_avg': round(mean(nums(rows, 'volume_growth_ratio')), 3) if nums(rows, 'volume_growth_ratio') else None,
        'disagreement_avg_bps': round(mean(nums(rows, 'disagreement_bps')), 2) if nums(rows, 'disagreement_bps') else None,
    }
    return out


def fee_by_utc_hour(rows):
    buckets = {}
    for r in rows:
        if not isinstance(r.get('fee_velocity'), (int, float)):
            continue
        hour = datetime.fromtimestamp(r['ts_ms'] / 1000, tz=timezone.utc).hour
        buckets.setdefault(hour, []).append(r['fee_velocity'])
    profile = {str(h): round(mean(v), 1) for h, v in sorted(buckets.items()) if v}
    if not profile:
        return {}
    ranked = sorted(profile.items(), key=lambda kv: kv[1], reverse=True)
    return {'avg_fee_velocity_by_hour': profile,
            'best_hours_utc': [h for h, _ in ranked[:4]],
            'worst_hours_utc': [h for h, _ in ranked[-4:]]}


def percentile_of(value, population):
    """Midrank percentile: ties count half, so a flat stretch of identical
    values ranks in its middle instead of at its top."""
    if value is None or not population:
        return None
    less = sum(1 for p in population if p < value)
    equal = sum(1 for p in population if p == value)
    return round(100.0 * (less + 0.5 * equal) / len(population), 1)


def vol_regime(rows):
    """Current 1h realized vol vs the distribution of rolling 1h vols over the window."""
    rets = [(r['ts_ms'], r['ret_5m_bps']) for r in rows if isinstance(r.get('ret_5m_bps'), (int, float))]
    if len(rets) < 24:
        return {}
    values = [v for _, v in rets]
    window = 12  # ~1h of 5m snapshots
    rolling = [stdev(values[i - window:i]) for i in range(window, len(values) + 1)]
    rolling = [v for v in rolling if v is not None]
    current = rolling[-1] if rolling else None
    pct = percentile_of(current, rolling)
    if current is None or pct is None:
        return {}
    if pct <= 33:
        label, range_pcts = 'calm', [0.6, 1.2, 1.8]
    elif pct <= 66:
        label, range_pcts = 'normal', [1.2, 2.4, 3.6]
    else:
        label, range_pcts = 'volatile', [2.4, 3.6, 4.8]
    return {'current_1h_vol_5m_bps': round(current, 2),
            'percentile_vs_72h': pct,
            'regime': label,
            'suggested_price_range_pct_candidates': range_pcts,
            'note': 'Width candidates are ± price-range percent; convert per pool via radius = round(pct * 100 / binStep). Narrow concentrates (more fees per dollar, exits sooner), wide survives movement. Heuristic evidence, not a rule; executor gates and live context decide.'}


def trend_regime_now(horizons):
    ret6 = (horizons.get('6h') or {}).get('price_return_pct')
    ret24 = (horizons.get('24h') or {}).get('price_return_pct')
    if ret6 is None or ret24 is None:
        return {}
    if ret6 >= TREND_UP_RET_6H_PCT and ret24 >= TREND_UP_RET_24H_PCT:
        label = 'up'
    elif ret6 <= TREND_DOWN_RET_6H_PCT and ret24 <= TREND_DOWN_RET_24H_PCT:
        label = 'down'
    else:
        label = 'flat'
    return {'regime': label,
            'ret_6h_pct': ret6,
            'ret_24h_pct': ret24,
            'note': 'Up requires 6h >= +1% and 24h >= +2%; down requires 6h <= -1% and 24h <= -2%. Evidence, not a rule; executor gates and live context decide.'}


def structure_regime_now(horizons):
    eff6 = (horizons.get('6h') or {}).get('trend_efficiency')
    eff24 = (horizons.get('24h') or {}).get('trend_efficiency')
    if eff6 is None or eff24 is None:
        return {}
    return {'trend_efficiency_6h': eff6,
            'trend_efficiency_24h': eff24,
            'suits_two_sided': eff6 < 0.35 and eff24 < 0.35,
            'note': 'Two-sided chop evidence requires 6h and 24h trend_efficiency < 0.35. Evidence, not a rule; executor gates and live context decide.'}


def build(rows, now_ms=None):
    now_ms = now_ms or int(time.time() * 1000)
    horizons = {}
    for h in HORIZONS_HOURS:
        cutoff = now_ms - h * 3600 * 1000
        subset = [r for r in rows if r['ts_ms'] >= cutoff]
        if subset:
            horizons[f'{h}h'] = window_summary(subset)
    last_72h = [r for r in rows if r['ts_ms'] >= now_ms - 72 * 3600 * 1000]
    return {
        'generated_at_ms': now_ms,
        'snapshots_total': len(rows),
        'span_hours': round((rows[-1]['ts_ms'] - rows[0]['ts_ms']) / 3600000, 1) if len(rows) >= 2 else 0,
        'horizons': horizons,
        'all_time': window_summary(rows) if rows else {},
        'fee_timing': fee_by_utc_hour(last_72h),
        'volatility_regime_now': vol_regime(last_72h),
        'trend_regime_now': trend_regime_now(horizons),
        'structure_regime_now': structure_regime_now(horizons),
        'how_to_use': 'Research surface for trends: compare horizons for direction (e.g. 1h vs 24h fee trend), '
                      'use fee_timing for when fees actually happen, use volatility_regime_now for range-width '
                      'evidence. Cite specific numbers in decisions and proposals.',
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--history', default='history/market_snapshots.jsonl')
    ap.add_argument('--no-features', action='store_true', help='force full packet history')
    ap.add_argument('--out', default='research/market_trends.json')
    ap.add_argument('--print-summary', action='store_true')
    args = ap.parse_args()
    history_path = ROOT / args.history
    features = ROOT / 'history' / 'features.jsonl'
    if not args.no_features and args.history == 'history/market_snapshots.jsonl' and features.exists():
        history_path = features  # compact working dataset, same schema subset
    rows = read_snapshots(history_path)
    result = build(rows)
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(result, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, out_path)
    if args.print_summary:
        print(json.dumps(result, sort_keys=True, indent=1))
    else:
        print(json.dumps({'ok': True, 'snapshots': len(rows),
                          'regime': (result.get('volatility_regime_now') or {}).get('regime')}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
