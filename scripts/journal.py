
#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, os, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DECISION_ACTIONS=('enter','hold','close','rebalance','claim_fees','swap','no_action')
ATTRIBUTED_ACTIONS=('enter','rebalance')
POSITION_ACTIONS=('close','claim_fees')
SIDES=('one_sided_usdc','one_sided_hype','two_sided')
PREDICTION_OPS=('>=','<=','>','<')
INVENTORY_POSTURE_OPS=('>','>=','<','<=')
INVENTORY_POSTURE_METRICS=('hype_price_usd','ret_6h_pct','ret_24h_pct')
INVENTORY_POSTURE_FIELDS=('reason','review_at_ms','target_hype_share_pct','invalidation')
MAX_INVENTORY_REVIEW_MS=7*24*60*60*1000
def _nonempty_str(record, key):
    if not isinstance(record.get(key), str) or not record.get(key): raise ValueError(f'missing_{key}')
def _number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float))
def _coerce_execution_status(record):
    if 'execution_status' not in record or record.get('execution_status') is None:
        return
    status=record.get('execution_status')
    if isinstance(status, dict):
        return
    if isinstance(status, str):
        record['execution_status']={'note':status}
        return
    record['execution_status']={'note':repr(status)[:200]}
def validate_decision(record):
    _coerce_execution_status(record)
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
def validate_inventory_posture(record, now_ms_=None):
    if not isinstance(record, dict): raise ValueError('record_must_be_object')
    unknown=set(record)-set(INVENTORY_POSTURE_FIELDS)
    if unknown: raise ValueError('unknown_fields: '+','.join(sorted(unknown)))
    _nonempty_str(record, 'reason')
    now=int(now_ms_ if now_ms_ is not None else time.time()*1000)
    if isinstance(record.get('review_at_ms'), bool) or not isinstance(record.get('review_at_ms'), int): raise ValueError('invalid_review_at_ms')
    if record.get('review_at_ms') <= now: raise ValueError('review_at_ms_not_future')
    if record.get('review_at_ms') > now + MAX_INVENTORY_REVIEW_MS: raise ValueError('review_at_ms_too_far')
    if not _number(record.get('target_hype_share_pct')) or not 0 <= float(record.get('target_hype_share_pct')) <= 100: raise ValueError('invalid_target_hype_share_pct')
    if 'invalidation' in record:
        inv=record.get('invalidation')
        if not isinstance(inv, dict) or set(inv) != {'metric','op','value'}: raise ValueError('invalid_invalidation')
        if inv.get('metric') not in INVENTORY_POSTURE_METRICS or inv.get('op') not in INVENTORY_POSTURE_OPS or not _number(inv.get('value')): raise ValueError('invalid_invalidation')
def _write_json(path, record):
    p=ROOT/path; p.parent.mkdir(parents=True, exist_ok=True)
    tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n'); tmp.replace(p)
def _append_jsonl(path, record):
    path.parent.mkdir(exist_ok=True)
    line=(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n').encode()
    fd=os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)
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
    if kind == 'inventory_posture':
        validate_inventory_posture(record)
        record=dict(record); record['written_at_ms']=int(time.time()*1000); record['author']='meteoratrader'
        _write_json(Path('state/inventory_posture.json'), record)
        return
    p=ROOT/'logs'/(kind+'.jsonl'); record.setdefault('ts_ms', int(time.time()*1000))
    _append_jsonl(p, record)
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('kind', choices=['decisions','executions','policy_changes','reflections','inventory_posture']); ap.add_argument('--json', required=True); a=ap.parse_args()
    try: record=json.loads(a.json)
    except Exception as e: print(json.dumps({'ok':False,'error':'json_parse: '+str(e)}), file=sys.stderr); return 1
    try: append(a.kind, record)
    except ValueError as e:
        prefix='inventory_posture_schema' if a.kind == 'inventory_posture' else 'decision_schema'
        print(json.dumps({'ok':False,'error':prefix+': '+str(e)}), file=sys.stderr); return 1
    print(json.dumps({'ok':True,'kind':a.kind})); return 0
if __name__=='__main__': raise SystemExit(main())
