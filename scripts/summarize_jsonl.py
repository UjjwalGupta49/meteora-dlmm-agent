#!/usr/bin/env python3
from _common import *

def main():
    ap = argparse.ArgumentParser(description='Summarize recent JSONL records compactly. Agent chooses limit/fields/filters.')
    ap.add_argument('--file', default='logs/experiences.jsonl')
    ap.add_argument('--limit', type=int, default=10)
    ap.add_argument('--where', action='append', default=[])
    ap.add_argument('--fields', default='ts_ms,type,target,market_condition,action,result,net_pnl_sol,lesson')
    args = ap.parse_args(); req = vars(args)
    try:
        rows = ensure_list(load_json(args.file, []))
        rows = apply_where(rows, args.where)
        rows = rows[-max(args.limit,0):]
        emit(True, 'summarize_jsonl', req, {'total_after_filter': len(rows), 'rows': select_fields(rows, args.fields)})
    except Exception as e:
        emit(False, 'summarize_jsonl', req, error=str(e)); raise SystemExit(1)
if __name__ == '__main__': main()
