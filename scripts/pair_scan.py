#!/usr/bin/env python3
"""Research-only Meteora DLMM pair scan; does not change trading universe."""
from __future__ import annotations
import json, os, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HYPE, USDC = '98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g', 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
CURRENT_PAIR = 'HYPE/USDC'
DEX_SEARCH = 'https://api.dexscreener.com/latest/dex/search?q=meteora'
DEX_HYPE = f'https://api.dexscreener.com/latest/dex/tokens/{HYPE}'
METEORA_POOL = 'https://dlmm.datapi.meteora.ag/pools/'
OUTPUT = ROOT / 'research' / 'pair_scan.json'
MIN_TVL_USD, MIN_VOLUME_H24_USD, TOP_N = 500_000, 250_000, 10
NOTE = 'Research-only shortlist. Trading universe is operator-owned; this file does not enable or recommend any pair.'


def http_json(url, timeout=12, headers=None):
    req = urllib.request.Request(url, headers=headers or {'User-Agent': 'meteora-agent/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, path)


def mint_listed(token):
    return isinstance(token, dict) and all(isinstance(token.get(k), str) and token.get(k) for k in ('address', 'name', 'symbol'))


def lp_fee_rate(pool_addr):
    pool = http_json(METEORA_POOL + pool_addr, timeout=8)
    cfg = pool.get('pool_config') or {}
    total = float(cfg.get('base_fee_pct') or 0) + float(pool.get('dynamic_fee_pct') or 0)
    return total / 100.0 * max(0.0, 1.0 - float(cfg.get('protocol_fee_pct') or 0) / 100.0)


def pair_row(row, fee_rate, pair_name=None):
    base, quote = row.get('baseToken') or {}, row.get('quoteToken') or {}
    tvl = float((row.get('liquidity') or {}).get('usd') or 0)
    vol = float((row.get('volume') or {}).get('h24') or 0)
    return {
        'pair': pair_name or f"{base.get('symbol')}/{quote.get('symbol')}",
        'base_mint': base.get('address'), 'quote_mint': quote.get('address'),
        'pool_address': row.get('pairAddress'), 'tvl_usd': tvl, 'volume_h24_usd': vol,
        'fee_rate': fee_rate,
        'fee_per_dollar_per_day': (vol * fee_rate / tvl) if fee_rate is not None and tvl > 0 else None,
    }


def eligible(row):
    if row.get('chainId') != 'solana' or row.get('dexId') != 'meteora' or 'DLMM' not in (row.get('labels') or []):
        return False
    base, quote = row.get('baseToken') or {}, row.get('quoteToken') or {}
    if not mint_listed(base) or not mint_listed(quote):
        return False
    tvl, vol = (row.get('liquidity') or {}).get('usd'), (row.get('volume') or {}).get('h24')
    return isinstance(tvl, (int, float)) and tvl >= MIN_TVL_USD and isinstance(vol, (int, float)) and vol >= MIN_VOLUME_H24_USD and isinstance(row.get('pairAddress'), str) and bool(row.get('pairAddress'))


def dedupe_best_volume(rows):
    best = {}
    for row in rows:
        key = tuple(sorted([(row.get('baseToken') or {}).get('address'), (row.get('quoteToken') or {}).get('address')]))
        vol = float((row.get('volume') or {}).get('h24') or 0)
        if key not in best or vol > float((best[key].get('volume') or {}).get('h24') or 0):
            best[key] = row
    return list(best.values())


def scan_pairs(pairs):
    out = []
    for row in dedupe_best_volume([row for row in pairs or [] if eligible(row)]):
        try:
            stats = pair_row(row, lp_fee_rate(row['pairAddress']))
        except Exception:
            continue
        if stats['fee_per_dollar_per_day'] is not None:
            out.append(stats)
    out.sort(key=lambda item: item['fee_per_dollar_per_day'], reverse=True)
    return out[:TOP_N]


def current_pair_stats(pairs):
    hype_usdc = [row for row in pairs or [] if row.get('chainId') == 'solana' and row.get('dexId') == 'meteora'
                 and 'DLMM' in (row.get('labels') or [])
                 and {(row.get('baseToken') or {}).get('address'), (row.get('quoteToken') or {}).get('address')} == {HYPE, USDC}]
    if not hype_usdc:
        return None
    row = max(hype_usdc, key=lambda item: float((item.get('volume') or {}).get('h24') or 0))
    try:
        return pair_row(row, lp_fee_rate(row['pairAddress']), CURRENT_PAIR)
    except Exception:
        return pair_row(row, None, CURRENT_PAIR)


def build_document(search_pairs, hype_pairs, now_ms=None):
    return {'generated_at_ms': now_ms if now_ms is not None else int(time.time() * 1000),
            'current_pair_stats': current_pair_stats(hype_pairs), 'top': scan_pairs(search_pairs), 'note': NOTE}


def main() -> int:
    try:
        document = build_document(*(http_json(u).get('pairs') or [] for u in (DEX_SEARCH, DEX_HYPE)))
    except Exception as e:
        print(json.dumps({'ok': False, 'reason': type(e).__name__, 'error': str(e)[:240]}))
        return 0
    write_json(OUTPUT, document)
    print(json.dumps({'ok': True, 'top': len(document.get('top') or []), 'written': True}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
