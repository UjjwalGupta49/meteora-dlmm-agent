#!/usr/bin/env python3
"""Compact feature file: the working dataset for the learning loops.

Each full market packet is ~27KB; the learning consumers (position ledger,
market trends, feature lab) read ~2% of it. This script strips a packet down
to exactly the fields those consumers use — keeping the SAME schema shape
(packet.derived.market / pools / fee_generation / positions) so consumers work
unchanged — and appends it to history/features.jsonl (~500x smaller).

Modes:
  (default)   append the latest packet's compact row (idempotent per ts_ms)
  --backfill  rebuild features.jsonl from history/market_snapshots.jsonl

The fat packet file remains the replay/debug archive; nothing on a schedule
needs to parse it anymore.
"""
from __future__ import annotations
import argparse, json, os
from pathlib import Path
try:
    from scripts.market_watch import BASE, QUOTE, ui
except ModuleNotFoundError:
    from market_watch import BASE, QUOTE, ui

ROOT = Path(__file__).resolve().parents[1]

POSITION_FIELDS = (
    'position', 'pool', 'value_usd', 'claimable_fee_usd',
    'activeBinHasPositionLiquidity', 'economically_out_of_range',
    'inactive_at_active_bin', 'out_of_range', 'in_range', 'edge_pct',
    'activeLiquidityEdgePct', 'tokenX_ui', 'tokenY_ui',
    'lowerBinId', 'upperBinId', 'activeBinId',
)
HTF_FIELDS = (
    'coverage_days', 'return_7d_pct', 'return_30d_pct',
    'price_vs_ma50_pct', 'drawdown_from_90d_high_pct',
)


def active_bin_depth_usd(pool: dict, base_price: float | None) -> float | None:
    if 'active_bin_depth_usd' in pool:
        return pool.get('active_bin_depth_usd')
    active = pool.get('activeBin') or {}
    tx = pool.get('tokenX') or {}
    ty = pool.get('tokenY') or {}
    if active.get('xAmount') is None or active.get('yAmount') is None or tx.get('decimals') is None or ty.get('decimals') is None:
        return None
    if base_price is None and (tx.get('mint') == BASE or ty.get('mint') == BASE):
        return None
    return (ui(active.get('xAmount'), tx.get('decimals')) * (base_price if tx.get('mint') == BASE else 1 if tx.get('mint') == QUOTE else 0)) + (ui(active.get('yAmount'), ty.get('decimals')) * (base_price if ty.get('mint') == BASE else 1 if ty.get('mint') == QUOTE else 0))


def strip_packet(packet: dict) -> dict | None:
    ts = packet.get('ts_ms')
    if not isinstance(ts, int) or ts <= 0:
        return None
    derived = packet.get('derived') or {}
    market = derived.get('market') or {}
    fee = derived.get('fee_generation') or {}
    base_price = derived.get('hype_price_usd')
    positions = []
    for p in derived.get('positions') or []:
        # keep only known fields, preserving field-absence semantics: the
        # ledger distinguishes "field missing" from "field false".
        positions.append({k: p[k] for k in POSITION_FIELDS if k in p})
    return {
        'ts_ms': ts,
        'derived': {
            'hype_price_usd': derived.get('hype_price_usd'),
            'base_price_usd': derived.get('base_price_usd'),
            'price_source_disagreement_bps': derived.get('price_source_disagreement_bps'),
            'market': {
                'price_returns_bps': market.get('price_returns_bps'),
                'rsi': {'current': (market.get('rsi') or {}).get('current'),
                        'slope': (market.get('rsi') or {}).get('slope')},
                'macd': {'histogram_delta': (market.get('macd') or {}).get('histogram_delta')},
                'volume_growth_ratio': market.get('volume_growth_ratio'),
                'volume_usd_5m': market.get('volume_usd_5m'),
                'htf': ({k: market['htf'].get(k) for k in HTF_FIELDS} if isinstance(market.get('htf'), dict) else None),
            },
            'pools': [{
                'pool': p.get('pool'),
                'tvl_usd': p.get('tvl_usd'),
                'active_bin_depth_usd': active_bin_depth_usd(p, base_price),
                'fee_velocity_usd_per_hour': p.get('fee_velocity_usd_per_hour'),
                'fee_per_dollar_per_hour': p.get('fee_per_dollar_per_hour'),
                'binStep': p.get('binStep'),
            } for p in derived.get('pools') or []],
            'fee_generation': {
                'fee_velocity_usd_per_hour': fee.get('fee_velocity_usd_per_hour'),
                'fee_velocity_change_pct': fee.get('fee_velocity_change_pct'),
                'position_fee_velocity_usd_per_hour': fee.get('position_fee_velocity_usd_per_hour'),
            },
            'positions': positions,
        },
    }


def last_ts(path: Path) -> int:
    if not path.exists():
        return 0
    ts = 0
    with path.open() as f:
        for line in f:
            if line.strip():
                try:
                    ts = max(ts, int(json.loads(line).get('ts_ms') or 0))
                except Exception:
                    continue
    return ts


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--packet', default='state/latest_market_packet.json')
    ap.add_argument('--history', default='history/market_snapshots.jsonl')
    ap.add_argument('--out', default='history/features.jsonl')
    ap.add_argument('--backfill', action='store_true')
    args = ap.parse_args()
    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.backfill:
        count = 0
        tmp = out_path.with_suffix('.jsonl.tmp')
        with (ROOT / args.history).open() as src, tmp.open('w') as dst:
            for line in src:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                packet = row.get('packet') if isinstance(row.get('packet'), dict) else row
                compact = strip_packet(packet or {})
                if compact:
                    dst.write(json.dumps(compact, sort_keys=True, separators=(',', ':')) + '\n')
                    count += 1
        os.replace(tmp, out_path)
        print(json.dumps({'ok': True, 'backfilled': count,
                          'bytes': out_path.stat().st_size}))
        return 0

    try:
        packet = json.loads((ROOT / args.packet).read_text())
    except Exception:
        print(json.dumps({'ok': False, 'reason': 'packet_unreadable'}))
        return 0
    compact = strip_packet(packet)
    if compact is None:
        print(json.dumps({'ok': False, 'reason': 'packet_invalid'}))
        return 0
    if compact['ts_ms'] <= last_ts(out_path):
        print(json.dumps({'ok': True, 'appended': False, 'reason': 'already_recorded'}))
        return 0
    with out_path.open('a') as f:
        f.write(json.dumps(compact, sort_keys=True, separators=(',', ':')) + '\n')
    print(json.dumps({'ok': True, 'appended': True, 'ts_ms': compact['ts_ms']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
