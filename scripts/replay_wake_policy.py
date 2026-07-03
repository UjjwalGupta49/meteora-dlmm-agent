#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, tempfile
from pathlib import Path
try:
    import market_watch as mw
except ModuleNotFoundError:
    from scripts import market_watch as mw
ROOT=Path(__file__).resolve().parents[1]
def load_json_file(path, default):
    p=Path(path); p=p if p.is_absolute() else ROOT/p
    try: return json.loads(p.read_text()) if p.exists() and p.read_text().strip() else default
    except Exception: return default
def rows(path):
    p=Path(path); p=p if p.is_absolute() else ROOT/p
    if not p.exists(): return []
    parsed=[]
    for line in p.read_text().splitlines():
        if not line.strip(): continue
        try: parsed.append(json.loads(line))
        except Exception: parsed.append({'_malformed':True})
    return parsed

def valid_ts(value): return isinstance(value,int) and value>0

def sort_ts(row):
    pkt=(row.get('packet') or row) if isinstance(row,dict) else {}
    return pkt.get('ts_ms') if valid_ts(pkt.get('ts_ms')) else 0

def replay_cooldown(reasons, policy, packet_ts_ms, seen):
    cooldown_ms=int(policy.get('cooldown_seconds') or 0)*1000; kept=[]
    for reason in reasons:
        key=mw.fingerprint(reason); last=seen.get(key); exempt=reason.get('cooldown_exempt') or reason.get('severity')=='critical'
        if exempt or cooldown_ms==0 or last is None or packet_ts_ms-last>=cooldown_ms:
            kept.append(reason); seen[key]=packet_ts_ms
    return kept
def eval_policy(rs, policy, limits):
    mw.validate_policy(policy)
    counts={'snapshots':0,'wakes':0,'non_wakes':0,'reasons':{},'malformed':0}
    seen={}
    ordered=sorted(rs,key=sort_ts)
    for r in ordered:
        if not isinstance(r,dict): counts['malformed']+=1; continue
        pkt=r.get('packet') or r
        if not isinstance(pkt,dict): counts['malformed']+=1; continue
        if not valid_ts(pkt.get('ts_ms')): counts['malformed']+=1; continue
        try: ev=mw.evaluate(pkt, policy, limits, apply_cd=False, external_state=False)
        except Exception:
            counts['malformed']+=1; continue
        counts['snapshots']+=1
        reasons=replay_cooldown(ev.get('reasons') or [],policy,int(pkt.get('ts_ms') or 0),seen)
        if reasons: counts['wakes']+=1
        else: counts['non_wakes']+=1
        for reason in reasons:
            code=reason.get('code','unknown'); counts['reasons'][code]=counts['reasons'].get(code,0)+1
    counts['wake_frequency']=counts['wakes']/counts['snapshots'] if counts['snapshots'] else 0
    return counts
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--history', default='history/market_snapshots.jsonl'); ap.add_argument('--current-policy', default='config/wake_conditions.json'); ap.add_argument('--proposed-policy'); args=ap.parse_args()
    rs=rows(args.history); limits=load_json_file('config/trading_limits.json', {})
    current=load_json_file(args.current_policy, {})
    mw.validate_policy(current)
    out={'ok':True,'current_policy_result':eval_policy(rs,current,limits),'proposed_policy_result':None}
    if args.proposed_policy:
        proposed=load_json_file(args.proposed_policy, {})
        mw.validate_policy(proposed)
        out['proposed_policy_result']=eval_policy(rs,proposed,limits)
        out['delta']={'wakes':out['proposed_policy_result']['wakes']-out['current_policy_result']['wakes'],'wake_frequency':out['proposed_policy_result']['wake_frequency']-out['current_policy_result']['wake_frequency']}
    print(json.dumps(out,indent=2,sort_keys=True))
if __name__=='__main__': main()
