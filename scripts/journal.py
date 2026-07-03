
#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def append(kind, record):
    p=ROOT/'logs'/(kind+'.jsonl'); p.parent.mkdir(exist_ok=True); record.setdefault('ts_ms', int(time.time()*1000)); p.open('a').write(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n')
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('kind', choices=['decisions','executions','policy_changes','reflections']); ap.add_argument('--json', required=True); a=ap.parse_args(); append(a.kind, json.loads(a.json)); print(json.dumps({'ok':True,'kind':a.kind}))
if __name__=='__main__': main()
