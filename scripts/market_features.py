
#!/usr/bin/env python3
from __future__ import annotations
import math, statistics, time
from typing import Any, Iterable

def now_ms() -> int: return int(time.time()*1000)

def safe_float(x: Any, default: float|None=None) -> float|None:
    try:
        if x is None: return default
        return float(x)
    except (TypeError, ValueError): return default

def pct_change(new: float|None, old: float|None) -> float|None:
    if new is None or old in (None, 0): return None
    return (new-old)/old*100.0

def bps_change(new: float|None, old: float|None) -> float|None:
    pc=pct_change(new, old)
    return None if pc is None else pc*100.0

def returns(values: list[float], steps: dict[str,int]) -> dict[str,float|None]:
    out={}
    for name,n in steps.items():
        out[name]=bps_change(values[-1], values[-1-n]) if len(values)>n else None
    return out

def rsi(values: list[float], period: int=14) -> list[float]:
    if len(values) < period+1: return []
    gains=[]; losses=[]
    for a,b in zip(values[:-1], values[1:]):
        d=b-a; gains.append(max(d,0)); losses.append(max(-d,0))
    rsis=[]
    avg_gain=sum(gains[:period])/period; avg_loss=sum(losses[:period])/period
    def calc(g,l): return 100.0 if l == 0 else 100 - 100/(1+g/l)
    rsis.append(calc(avg_gain, avg_loss))
    for g,l in zip(gains[period:], losses[period:]):
        avg_gain=(avg_gain*(period-1)+g)/period
        avg_loss=(avg_loss*(period-1)+l)/period
        rsis.append(calc(avg_gain, avg_loss))
    return rsis

def ema(values: list[float], period: int) -> list[float]:
    if not values: return []
    k=2/(period+1); out=[values[0]]
    for v in values[1:]: out.append(v*k + out[-1]*(1-k))
    return out

def macd(values: list[float], fast:int=12, slow:int=26, signal:int=9) -> dict[str,list[float]]:
    if len(values) < slow: return {"macd":[], "signal":[], "histogram":[]}
    ef=ema(values, fast); es=ema(values, slow)
    line=[a-b for a,b in zip(ef[-len(es):], es)]
    sig=ema(line, signal)
    hist=[m-s for m,s in zip(line[-len(sig):], sig)]
    return {"macd": line[-len(sig):], "signal": sig, "histogram": hist}

def slope(values: list[float]) -> float|None:
    if len(values)<2: return None
    xs=list(range(len(values))); xm=sum(xs)/len(xs); ym=sum(values)/len(values)
    den=sum((x-xm)**2 for x in xs)
    return None if den==0 else sum((x-xm)*(y-ym) for x,y in zip(xs,values))/den

def crossings(values: list[float], levels=(30,50,70)) -> list[dict[str,Any]]:
    out=[]
    for a,b in zip(values[:-1], values[1:]):
        for lvl in levels:
            if a < lvl <= b: out.append({"level":lvl,"direction":"up"})
            if a > lvl >= b: out.append({"level":lvl,"direction":"down"})
    return out[-6:]

def volatility(values: list[float], window:int=12) -> float|None:
    if len(values) < window+1: return None
    rets=[]
    for a,b in zip(values[-window-1:-1], values[-window:]):
        if a: rets.append((b-a)/a)
    return statistics.pstdev(rets)*math.sqrt(window)*100 if len(rets)>1 else None

def summarize_ohlcv(klines: list[list[Any]]) -> dict[str,Any]:
    closes=[float(k[4]) for k in klines]
    volumes=[float(k[7]) if len(k)>7 else float(k[5]) for k in klines]
    r=rsi(closes,14); m=macd(closes); vol=volatility(closes,12)
    prev_vol=volatility(closes[:-1],12) if len(closes)>13 else None
    recent_vol=sum(volumes[-1:]) if volumes else None
    base=sum(volumes[-13:-1])/12 if len(volumes)>=13 else None
    return {
      "price": closes[-1] if closes else None,
      "price_history": closes[-24:],
      "price_returns_bps": returns(closes, {"5m":1,"15m":3,"1h":12}) if closes else {},
      "volume_usd_5m": recent_vol,
      "volume_usd_15m": sum(volumes[-3:]) if len(volumes)>=3 else None,
      "volume_usd_1h": sum(volumes[-12:]) if len(volumes)>=12 else None,
      "volume_history": volumes[-24:],
      "volume_growth_ratio": (recent_vol/base if recent_vol is not None and base else None),
      "rsi": {"array": r[-12:], "current": r[-1] if r else None, "slope": slope(r[-6:]) if r else None, "crossings": crossings(r[-12:])},
      "macd": {"macd": m["macd"][-6:], "signal": m["signal"][-6:], "histogram": m["histogram"][-6:], "histogram_delta": (m["histogram"][-1]-m["histogram"][-2]) if len(m["histogram"])>=2 else None, "crossovers": macd_crossovers(m)},
      "volatility": {"current": vol, "previous": prev_vol, "change_pct": pct_change(vol, prev_vol)}
    }

def macd_crossovers(m: dict[str,list[float]]) -> list[dict[str,str]]:
    out=[]; ml=m.get('macd',[]); sig=m.get('signal',[])
    for a1,b1,a2,b2 in zip(ml[:-1], sig[:-1], ml[1:], sig[1:]):
        if a1 < b1 <= a2: out.append({"direction":"bullish"})
        if a1 > b1 >= a2: out.append({"direction":"bearish"})
    return out[-4:]
