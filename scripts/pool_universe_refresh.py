#!/usr/bin/env python3
"""Refresh the tradable HYPE/USDC DLMM pool whitelist from DexScreener + on-chain snapshot."""
from __future__ import annotations
import argparse
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HYPE = '98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g'
USDC = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
PAIR = 'HYPE/USDC'
DEXSCREENER_URL = f'https://api.dexscreener.com/latest/dex/tokens/{HYPE}'
SOURCE = 'pool_universe_refresh:dexscreener+dlmm_snapshot'
DEFAULT_MIN_TVL_USD = 50_000
DEFAULT_MIN_VOLUME_H24_USD = 1_000
FORBIDDEN_ENV = {
    'SOLANA_PRIVATE_KEY_BS58',
    'SOLANA_PRIVATE_KEY_BS64',
    'PRIVATE_KEY',
    'WALLET_PRIVATE_KEY',
    'JUPITER_API_KEY',
}
POOLS_PATH = ROOT / 'config' / 'pools.json'


def http_json(url, timeout=12, headers=None, body=None):
    req = urllib.request.Request(url, data=body, headers=headers or {'User-Agent': 'meteora-agent/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def resolve_node_binary():
    found = shutil.which('node')
    if found:
        return found
    fallback = Path('/usr/local/bin/node')
    if fallback.is_file():
        return str(fallback)
    raise RuntimeError('node_not_found: node not found in PATH or /usr/local/bin/node')


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + '\n')
    os.replace(tmp, path)


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except Exception:
        return default


def select_pools(pairs, min_tvl_usd, min_volume_h24_usd):
    allowed = {HYPE, USDC}
    survivors = []
    for row in pairs or []:
        if row.get('chainId') != 'solana':
            continue
        if row.get('dexId') != 'meteora':
            continue
        base = (row.get('baseToken') or {}).get('address')
        quote = (row.get('quoteToken') or {}).get('address')
        if {base, quote} != allowed:
            continue
        liq = (row.get('liquidity') or {}).get('usd')
        vol = (row.get('volume') or {}).get('h24')
        if not isinstance(liq, (int, float)) or liq < min_tvl_usd:
            continue
        if not isinstance(vol, (int, float)) or vol < min_volume_h24_usd:
            continue
        addr = row.get('pairAddress')
        if isinstance(addr, str) and addr:
            survivors.append((vol, addr))
    survivors.sort(key=lambda item: item[0], reverse=True)
    return [addr for _, addr in survivors]


def pair_ok(pool_row, hype=HYPE, usdc=USDC):
    return {
        (pool_row.get('tokenX') or {}).get('mint'),
        (pool_row.get('tokenY') or {}).get('mint'),
    } == {hype, usdc}


def filter_verified_pools(snapshot_rows):
    verified = []
    for row in snapshot_rows or []:
        if row.get('error'):
            continue
        if not pair_ok(row):
            continue
        pool = row.get('pool')
        if isinstance(pool, str) and pool:
            verified.append(pool)
    return verified


def can_write_universe(verified_pools):
    return len(verified_pools) >= 1


def pool_diff(previous, verified):
    prev = set(previous or [])
    new = set(verified or [])
    return sorted(prev - new), sorted(new - prev)


def build_pools_document(pools, now_ms=None):
    return {
        'pair': PAIR,
        'pools': list(pools),
        'source': SOURCE,
        'updated_at_ms': now_ms if now_ms is not None else int(time.time() * 1000),
    }


def verify_pools_on_chain(pool_addrs):
    if not pool_addrs:
        return []
    env = {k: v for k, v in os.environ.items() if k not in FORBIDDEN_ENV}
    cp = subprocess.run(
        [
            resolve_node_binary(),
            str(ROOT / 'scripts/meteora_pool_snapshot.cjs'),
            ','.join(pool_addrs),
            '',
        ],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        timeout=120,
    )
    if cp.returncode:
        raise RuntimeError((cp.stderr or cp.stdout or 'snapshot_failed')[:300])
    payload = json.loads(cp.stdout)
    return filter_verified_pools(payload.get('data') or [])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--min-tvl-usd', type=float, default=DEFAULT_MIN_TVL_USD)
    ap.add_argument('--min-volume-h24-usd', type=float, default=DEFAULT_MIN_VOLUME_H24_USD)
    args = ap.parse_args()

    previous_doc = load_json(POOLS_PATH, {})
    previous_pools = previous_doc.get('pools') if isinstance(previous_doc.get('pools'), list) else []

    try:
        dex = http_json(DEXSCREENER_URL)
        candidates = select_pools(dex.get('pairs') or [], args.min_tvl_usd, args.min_volume_h24_usd)
        verified = verify_pools_on_chain(candidates)
    except Exception as e:
        print(json.dumps({'ok': False, 'reason': type(e).__name__, 'error': str(e)[:240]}))
        return 1

    dropped, added = pool_diff(previous_pools, verified)
    summary = {
        'ok': True,
        'written': False,
        'pools': len(verified),
        'dropped': dropped,
        'added': added,
    }

    if not can_write_universe(verified):
        summary['ok'] = False
        summary['reason'] = 'no_verified_pools'
        print(json.dumps(summary))
        return 1

    document = build_pools_document(verified)
    if args.dry_run:
        print(json.dumps(document, sort_keys=True, indent=1))
    else:
        write_json(POOLS_PATH, document)
        summary['written'] = True

    print(json.dumps(summary))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
