#!/usr/bin/env python3
"""Rotate history/market_snapshots.jsonl: keep the newest --keep-rows in the
live file (30 days at 5-min cadence = 8640), gzip the remainder into
history/archive/. The position ledger preserves rows for positions that
predate the live window, so rotation loses no learning data."""
from __future__ import annotations
import argparse, gzip, json, os, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', default='history/market_snapshots.jsonl')
    ap.add_argument('--max-rows', type=int, default=12960)  # ~45 days
    ap.add_argument('--keep-rows', type=int, default=8640)  # ~30 days
    args = ap.parse_args()

    path = ROOT / args.file
    if not path.exists():
        print(json.dumps({'ok': True, 'rotated': False, 'reason': 'missing_file'}))
        return 0
    lines = path.read_text().splitlines()
    if len(lines) <= args.max_rows:
        print(json.dumps({'ok': True, 'rotated': False, 'rows': len(lines)}))
        return 0

    stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
    archive_dir = ROOT / 'history' / 'archive'
    archive_dir.mkdir(parents=True, exist_ok=True)
    old, keep = lines[:-args.keep_rows], lines[-args.keep_rows:]
    archive_path = archive_dir / f'market_snapshots-{stamp}.jsonl.gz'
    with gzip.open(archive_path, 'wt') as f:
        f.write('\n'.join(old) + '\n')
    tmp = path.with_suffix('.jsonl.tmp')
    tmp.write_text('\n'.join(keep) + '\n')
    os.replace(tmp, path)
    print(json.dumps({'ok': True, 'rotated': True, 'archived_rows': len(old),
                      'kept_rows': len(keep), 'archive': str(archive_path)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
