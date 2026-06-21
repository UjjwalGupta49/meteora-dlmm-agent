#!/usr/bin/env python3
from _common import *

def main():
    ap = argparse.ArgumentParser(description='Generic parameterized read-only HTTP JSON fetch. Agent chooses URL/params. No secrets printed.')
    ap.add_argument('--url', required=True)
    ap.add_argument('--param', action='append', default=[], help='Query param key=value; repeatable')
    ap.add_argument('--timeout', type=float, default=20)
    ap.add_argument('--fields', default=None, help='If top-level object/list, keep fields in returned rows/object')
    args = ap.parse_args(); req = {'url': args.url, 'param': args.param, 'timeout': args.timeout, 'fields': args.fields}
    try:
        params = []
        for item in args.param:
            if '=' not in item: raise ValueError(f'Bad --param {item!r}; expected key=value')
            k,v = item.split('=',1); params.append((k,v))
        url = args.url
        if params:
            sep = '&' if '?' in url else '?'
            url = url + sep + urllib.parse.urlencode(params)
        with urllib.request.urlopen(url, timeout=args.timeout) as resp:
            body = resp.read().decode('utf-8')
            data = json.loads(body)
        emit(True, 'http_json', req, select_fields(data, args.fields))
    except Exception as e:
        emit(False, 'http_json', req, error=str(e)); raise SystemExit(1)
if __name__ == '__main__': main()
