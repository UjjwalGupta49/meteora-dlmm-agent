#!/usr/bin/env python3
from __future__ import annotations
import json, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CLOCK_TOLERANCE_MS=30_000
def load(p, default):
    f=ROOT/p
    try: return json.loads(f.read_text()) if f.exists() and f.read_text().strip() else default
    except Exception as e: return {'_malformed':str(e)}
def false(reason): print(json.dumps({'wakeAgent':False,'gate_error':reason}, sort_keys=True))
def wake(reason, severity='high'):
    print(json.dumps({'wakeAgent':True,'reasons':[{'code':reason,'severity':severity}],'compact_context':{},'latest_packet_path':'state/latest_market_packet.json','limits_path':'config/trading_limits.json','memory_path':'MEMORY.md','prompt_path':'prompts/trade-decision.md'}, sort_keys=True))
def as_int(value):
    try: return int(value)
    except Exception: return 0
def max_age_ms(limits):
    value=limits.get('max_data_age_seconds',180)
    try: seconds=int(value)
    except Exception: return None
    if seconds<=0: return None
    return seconds*1000
def main():
    ev=load(Path('state/latest_wake_evaluation.json'), {})
    pkt=load(Path('state/latest_market_packet.json'), {})
    lim=load(Path('config/trading_limits.json'), {'max_data_age_seconds':180})
    if ev.get('_malformed') or pkt.get('_malformed') or not isinstance(ev,dict) or not isinstance(pkt,dict):
        wake('gate_malformed_state'); return
    if lim.get('_malformed') or not isinstance(lim,dict):
        wake('gate_malformed_limits'); return
    now=int(time.time()*1000); max_age=max_age_ms(lim)
    if max_age is None:
        wake('gate_malformed_limits'); return
    ev_ts=as_int(ev.get('evaluated_at_ms')); pkt_ts=as_int(pkt.get('ts_ms')); ev_pkt_ts=ev.get('packet_ts_ms')
    if ev_pkt_ts != pkt_ts:
        wake('gate_incoherent_state'); return
    if ev_ts>now+CLOCK_TOLERANCE_MS or pkt_ts>now+CLOCK_TOLERANCE_MS:
        wake('gate_future_dated_state'); return
    if not ev_ts or not pkt_ts or now-ev_ts>max_age or now-pkt_ts>max_age:
        # fail closed: wake LLM only for stale state if evaluation itself requested it; otherwise no trading.
        wake('gate_stale_state'); return
    if not ev.get('wakeAgent'):
        print('{"wakeAgent": false}'); return
    ctx={'wakeAgent': True,'reasons': ev.get('reasons',[]),'compact_context': ev.get('compact_context',{}),'latest_packet_path': 'state/latest_market_packet.json','limits_path': 'config/trading_limits.json','memory_path': 'MEMORY.md','prompt_path': 'prompts/trade-decision.md','source_status': {k:v.get('ok') for k,v in (pkt.get('sources') or {}).items()}}
    print(json.dumps(ctx, sort_keys=True))
if __name__=='__main__': main()
