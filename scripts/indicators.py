#!/usr/bin/env python3
from _common import *

def closes_from_candles(candles, price_field):
    vals = []
    for c in candles:
        if isinstance(c, dict): vals.append(float(c[price_field]))
        else: vals.append(float(c))
    return vals

def rsi(values, period):
    if len(values) < period + 1: return None
    gains, losses = [], []
    for i in range(1, len(values)):
        diff = values[i] - values[i-1]
        gains.append(max(diff, 0.0)); losses.append(max(-diff, 0.0))
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))

def sma(values, period):
    if len(values) < period: return None
    return sum(values[-period:]) / period

def ema(values, period):
    if len(values) < period: return None
    k = 2/(period+1)
    e = sum(values[:period]) / period
    for v in values[period:]: e = v*k + e*(1-k)
    return e

def returns(values):
    if len(values) < 2 or values[0] == 0: return None
    return (values[-1] / values[0] - 1) * 100

def volatility(values):
    if len(values) < 2: return None
    rets = []
    for a,b in zip(values, values[1:]):
        if a != 0: rets.append((b/a)-1)
    if len(rets) < 2: return 0.0
    mean = sum(rets)/len(rets)
    var = sum((x-mean)**2 for x in rets)/(len(rets)-1)
    return math.sqrt(var) * 100

def max_drawdown(values):
    peak = None; max_dd = 0.0
    for v in values:
        peak = v if peak is None else max(peak, v)
        if peak: max_dd = min(max_dd, (v/peak - 1) * 100)
    return max_dd

def main():
    ap = argparse.ArgumentParser(description='Calculate requested indicators from supplied candles/prices. No fetching, no strategy decisions.')
    ap.add_argument('--candles', required=True, help='JSON/JSONL array of candles or prices')
    ap.add_argument('--price-field', default='close')
    ap.add_argument('--indicators', default='rsi', help='Comma list: rsi,sma,ema,return,volatility,drawdown')
    ap.add_argument('--rsi-period', type=int, default=14)
    ap.add_argument('--sma-periods', default='20')
    ap.add_argument('--ema-periods', default='20')
    ap.add_argument('--last', type=int, default=0, help='Use only last N candles/prices; 0 means all')
    args = ap.parse_args(); req = vars(args)
    try:
        candles = ensure_list(load_json(args.candles, []))
        if args.last and args.last > 0: candles = candles[-args.last:]
        values = closes_from_candles(candles, args.price_field)
        chosen = [x.strip() for x in args.indicators.split(',') if x.strip()]
        out = {'count': len(values), 'first': values[0] if values else None, 'last': values[-1] if values else None, 'indicators': {}}
        if 'rsi' in chosen: out['indicators'][f'rsi_{args.rsi_period}'] = rsi(values, args.rsi_period)
        if 'sma' in chosen:
            for p in [int(x) for x in args.sma_periods.split(',') if x.strip()]: out['indicators'][f'sma_{p}'] = sma(values, p)
        if 'ema' in chosen:
            for p in [int(x) for x in args.ema_periods.split(',') if x.strip()]: out['indicators'][f'ema_{p}'] = ema(values, p)
        if 'return' in chosen: out['indicators']['return_pct_window'] = returns(values)
        if 'volatility' in chosen: out['indicators']['volatility_pct_per_step'] = volatility(values)
        if 'drawdown' in chosen: out['indicators']['max_drawdown_pct'] = max_drawdown(values)
        emit(True, 'indicators', req, out)
    except Exception as e:
        emit(False, 'indicators', req, error=str(e)); raise SystemExit(1)
if __name__ == '__main__': main()
