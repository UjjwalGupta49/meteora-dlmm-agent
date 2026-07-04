
#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DECISION_ACTIONS=('enter','hold','close','rebalance','claim_fees','swap','no_action')
ATTRIBUTED_ACTIONS=('enter','rebalance')
POSITION_ACTIONS=('close','claim_fees')
SIDES=('one_sided_usdc','one_sided_hype','two_sided')
PREDICTION_OPS=('>=','<=','>','<')
def _nonempty_str(record, key):
    if not isinstance(record.get(key), str) or not record.get(key): raise ValueError(f'missing_{key}')
def _number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float))
def validate_decision(record):
    if not isinstance(record.get('schema_version'), int) or record.get('schema_version') != 2: raise ValueError('schema_version_must_be_2')
    if record.get('action') not in DECISION_ACTIONS: raise ValueError('invalid_action')
    if not isinstance(record.get('wake_reasons'), list) or not all(isinstance(x, str) for x in record.get('wake_reasons')): raise ValueError('invalid_wake_reasons')
    if not isinstance(record.get('rationale'), (str, list)): raise ValueError('invalid_rationale')
    if record.get('action') in ATTRIBUTED_ACTIONS:
        for k in ('strategy_id','pool','prediction','invalidation_trigger'): _nonempty_str(record, k)
        if record.get('side') not in SIDES: raise ValueError('invalid_side')
        if isinstance(record.get('bin_radius'), bool) or not isinstance(record.get('bin_radius'), int) or not 1 <= record.get('bin_radius') <= 34: raise ValueError('invalid_bin_radius')
        if 'prediction_check' in record:
            pc=record.get('prediction_check')
            if not isinstance(pc, dict) or set(pc) != {'metric','op','value','horizon_hours'}: raise ValueError('invalid_prediction_check')
            if not isinstance(pc.get('metric'), str) or pc.get('op') not in PREDICTION_OPS or not _number(pc.get('value')) or not _number(pc.get('horizon_hours')) or pc.get('horizon_hours') <= 0: raise ValueError('invalid_prediction_check')
    if record.get('action') in POSITION_ACTIONS:
        for k in ('pool','position'): _nonempty_str(record, k)
def _invalidation_registry():
    try:
        data=json.loads((ROOT/'state'/'invalidation_registry.json').read_text())
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}
def _reject_duplicate_prediction(record):
    pred=record.get('prediction'); pos=record.get('position')
    if not isinstance(pred, str): return
    for k,v in _invalidation_registry().items():
        if k != pos and isinstance(v, dict) and v.get('prediction') == pred: raise ValueError('duplicate_prediction')
def append(kind, record):
    if kind == 'decisions':
        if not isinstance(record, dict): raise ValueError('record_must_be_object')
        record.setdefault('schema_version', 2); validate_decision(record)
        if record.get('action') in ATTRIBUTED_ACTIONS: _reject_duplicate_prediction(record)
    p=ROOT/'logs'/(kind+'.jsonl'); p.parent.mkdir(exist_ok=True); record.setdefault('ts_ms', int(time.time()*1000))
    with p.open('a') as f: f.write(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n')
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('kind', choices=['decisions','executions','policy_changes','reflections']); ap.add_argument('--json', required=True); a=ap.parse_args(); record=json.loads(a.json)
    try: append(a.kind, record)
    except ValueError as e: print(json.dumps({'ok':False,'error':'decision_schema: '+str(e)}), file=sys.stderr); return 1
    print(json.dumps({'ok':True,'kind':a.kind})); return 0
if __name__=='__main__': raise SystemExit(main())
