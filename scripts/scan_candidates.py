#!/usr/bin/env python3
from _common import *

def main():
    ap = argparse.ArgumentParser(description='Return compact candidate rows. No hidden thresholds; agent chooses filters and sort.')
    ap.add_argument('--file', default='state/candidates.json')
    ap.add_argument('--limit', type=int, default=5)
    ap.add_argument('--offset', type=int, default=0)
    ap.add_argument('--where', action='append', default=[], help='Filter key:op:value')
    ap.add_argument('--sort-by', default=None, help='Optional dotted field chosen by agent')
    ap.add_argument('--descending', action='store_true')
    ap.add_argument('--fields', default=None, help='Comma-separated fields to keep')
    args = ap.parse_args(); req = vars(args)
    try:
        rows = ensure_list(load_json(args.file, []))
        rows = apply_where(rows, args.where)
        if args.sort_by:
            rows = sorted(rows, key=lambda r: (get_by_dotted(r, args.sort_by) is None, get_by_dotted(r, args.sort_by)), reverse=args.descending)
        total = len(rows)
        rows = rows[max(args.offset,0): max(args.offset,0)+max(args.limit,0)]
        emit(True, 'scan_candidates', req, {'total_matched': total, 'rows': select_fields(rows, args.fields)})
    except Exception as e:
        emit(False, 'scan_candidates', req, error=str(e)); raise SystemExit(1)
if __name__ == '__main__': main()
