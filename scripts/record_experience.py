#!/usr/bin/env python3
from _common import *

def main():
    ap = argparse.ArgumentParser(description='Append compact LLM-readable experience record. Agent supplies all semantics.')
    ap.add_argument('--log-file', default='logs/experiences.jsonl')
    ap.add_argument('--type', default='lp_experience')
    ap.add_argument('--target', default=None)
    ap.add_argument('--market-condition', default=None)
    ap.add_argument('--action', default=None)
    ap.add_argument('--result', default=None)
    ap.add_argument('--net-pnl-sol', type=float, default=None)
    ap.add_argument('--lesson', required=True)
    ap.add_argument('--data-used', default='', help='Comma-separated data sources/indicators used')
    ap.add_argument('--extra-json', default=None, help='Optional JSON object string for additional compact fields')
    args = ap.parse_args(); req = vars(args).copy(); req.pop('lesson', None)
    try:
        rec = {
            'ts_ms': now_ms(),
            'type': args.type,
            'target': args.target,
            'market_condition': args.market_condition,
            'action': args.action,
            'result': args.result,
            'net_pnl_sol': args.net_pnl_sol,
            'data_used': [x.strip() for x in args.data_used.split(',') if x.strip()],
            'lesson': args.lesson
        }
        if args.extra_json:
            extra = json.loads(args.extra_json)
            if not isinstance(extra, dict): raise ValueError('--extra-json must be a JSON object')
            rec.update(extra)
        rec = {k:v for k,v in rec.items() if v is not None}
        append_jsonl(args.log_file, rec)
        emit(True, 'record_experience', req, {'recorded': rec, 'honcho_candidate_lesson': args.lesson})
    except Exception as e:
        emit(False, 'record_experience', req, error=str(e)); raise SystemExit(1)
if __name__ == '__main__': main()
