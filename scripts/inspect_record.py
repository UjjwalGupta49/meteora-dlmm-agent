#!/usr/bin/env python3
from _common import *

def main():
    ap = argparse.ArgumentParser(description='Inspect one record from JSON/JSONL by arbitrary key/value.')
    ap.add_argument('--file', required=True)
    ap.add_argument('--key', default='id')
    ap.add_argument('--value', required=True)
    ap.add_argument('--fields', default=None)
    args = ap.parse_args(); req = vars(args)
    try:
        rows = ensure_list(load_json(args.file, []))
        matches = [r for r in rows if isinstance(r, dict) and str(get_by_dotted(r, args.key)) == str(args.value)]
        emit(True, 'inspect_record', req, {'matches': len(matches), 'record': select_fields(matches[0], args.fields) if matches else None})
    except Exception as e:
        emit(False, 'inspect_record', req, error=str(e)); raise SystemExit(1)
if __name__ == '__main__': main()
