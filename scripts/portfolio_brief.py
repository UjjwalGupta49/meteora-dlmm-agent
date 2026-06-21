#!/usr/bin/env python3
from _common import *

def main():
    ap = argparse.ArgumentParser(description='Return compact position rows. Agent controls filters/fields/limit.')
    ap.add_argument('--positions-file', default='state/open_positions.json')
    ap.add_argument('--limit', type=int, default=10)
    ap.add_argument('--offset', type=int, default=0)
    ap.add_argument('--risk-only', action='store_true', help='Return rows already marked with risk/status flags; does not invent risk.')
    ap.add_argument('--where', action='append', default=[], help='Filter key:op:value, op eq/ne/gt/gte/lt/lte/contains/exists')
    ap.add_argument('--sort-by', default=None, help='Optional dotted field to sort by')
    ap.add_argument('--descending', action='store_true')
    ap.add_argument('--fields', default=None, help='Comma-separated fields to keep')
    args = ap.parse_args(); req = vars(args)
    try:
        rows = ensure_list(load_json(args.positions_file, []))
        if args.risk_only:
            rows = [r for r in rows if isinstance(r, dict) and (r.get('risk_flag') or r.get('status') in ('at_risk','oor','near_edge'))]
        rows = apply_where(rows, args.where)
        if args.sort_by:
            rows = sorted(rows, key=lambda r: (get_by_dotted(r, args.sort_by) is None, get_by_dotted(r, args.sort_by)), reverse=args.descending)
        total = len(rows)
        rows = rows[max(args.offset,0): max(args.offset,0)+max(args.limit,0)]
        emit(True, 'portfolio_brief', req, {'total_matched': total, 'rows': select_fields(rows, args.fields)})
    except Exception as e:
        emit(False, 'portfolio_brief', req, error=str(e)); raise SystemExit(1)
if __name__ == '__main__': main()
