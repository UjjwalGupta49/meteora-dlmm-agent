#!/usr/bin/env python3
from __future__ import annotations
import argparse, copy, datetime, hashlib, json, os, re, shutil, statistics, subprocess, time, urllib.request, urllib.parse
from pathlib import Path
try:
    from market_features import summarize_ohlcv, pct_change, bps_change, now_ms
except ModuleNotFoundError:
    from scripts.market_features import summarize_ohlcv, pct_change, bps_change, now_ms
ROOT=Path(__file__).resolve().parents[1]
HERMES_ENV=Path.home()/'.hermes'/'.env'
SOL='So11111111111111111111111111111111111111112'  # SOL is retained only for gas / fee-reserve checks.
BASE_SYMBOL='HYPE'
BASE='98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g'
BASE_DECIMALS=9
QUOTE_SYMBOL='USDC'
QUOTE='EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
USDC=QUOTE
PAIR=f'{BASE_SYMBOL}/{QUOTE_SYMBOL}'
UNIVERSE=f'Meteora {PAIR}'
DEFAULT_POOLS=['ANCx141SujgVdbKz9NTEH8F38qWsnyyXsVju64aU3qLB','6F4rVnmVc1A2QDqpHn5cpQZfXugapFbGZTXEyaakpvVQ','F2BstVuVWqBntH439tz7UXRHDwfCUFsrDzniZ2qjKLRT','DXfnX2oCJAcfBC8A7MB1UamcrT9eeERxWP2RduHkrbN','4vQaxcqAyJFcHXZg8o8XhmibJAwSW3CWDgfuRJUoE7wr']
FORBIDDEN_ENV={'SOLANA_PRIVATE_KEY_BS58','SOLANA_PRIVATE_KEY_BS64','PRIVATE_KEY','WALLET_PRIVATE_KEY','JUPITER_API_KEY'}
PUBLIC_ENV_ALLOWLIST={'SOLANA_PUBLIC_KEY','SOLANA_RPC_URL'}
IMPLEMENTED_CONDITIONS={'emergency_stop','stale_or_disagreeing_data','pending_transaction','position_range_risk','position_liquidity_inactive','material_price_move','volume_growth','fee_velocity_change','post_close_review_due','flat_entry_review','entry_opportunity','active_portfolio_review','inventory_below_band','claim_fees_due','strategy_recommendation','invalidation_breach'}
DEFAULT_MAX_ECON_OOR_HOURS=2.0
DEFAULT_MIN_POSITION_FEE_VELOCITY_USD_PER_HOUR=0.002
PERSISTENT_CODES=('out_of_range','position_liquidity_inactive','position_near_edge','pending_transaction','fee_velocity_change','flat_entry_review','inventory_below_band')
COOLDOWN_STATE_TTL_MS=24*60*60*1000
HTF_CACHE_PATH=Path('state/htf_cache.json')
HTF_REFRESH_MS=60*60*1000
HTF_STALE_MS=6*60*60*1000
ENTRY_OPPORTUNITY_DEFAULTS={'entry_opportunity_margin_neutral':1.5,'entry_opportunity_margin_bear':2.5,'entry_opportunity_reference_range_pct':1.2,'entry_opportunity_horizon_hours':6,'entry_opportunity_min_usd':25,'entry_opportunity_min_lifetime_edge_usd':0.88,'entry_opportunity_lifetime_hours':21}
ACTIVE_PENDING_STATUSES=('built','intent','intent_prepared','building','simulated_ready','sending','submitted','unknown','partial','rebalance_step_pending','rebalance_remove_intent','rebalance_remove_confirmed','rebalance_add_ready','rebalance_add_intent')
MIDCAP_WATCHLIST_PATH=Path('research/midcap_watchlist.json')
MIDCAP_WATCHLIST_FRESH_MS=6*60*60*1000
MAX_MIDCAP_WATCHLIST_POOLS=3
POOL_ADDRESS_RE=re.compile(r'[1-9A-HJ-NP-Za-km-z]{32,44}')

def safe_error(value):
    return re.sub(r"https?://[^\s'\"/]+(?:/[^\s'\"]*)?", '[redacted-url]', str(value))

def load_env_file_allowlist(path=HERMES_ENV, allowlist=PUBLIC_ENV_ALLOWLIST):
    loaded=[]
    if not path.exists(): return loaded
    for raw in path.read_text(errors='ignore').splitlines():
        line=raw.strip()
        if not line or line.startswith('#') or '=' not in line: continue
        k,v=line.split('=',1); k=k.strip(); v=v.strip().strip('"').strip("'")
        if k in allowlist and k not in os.environ:
            os.environ[k]=v; loaded.append(k)
    return loaded

def load_json(path, default):
    p=ROOT/path
    try:
        text=p.read_text()
        return json.loads(text) if text.strip() else default
    except Exception:
        return default

def load_json_checked(path, default, expected_type=None, empty_is_error=False, missing_is_error=False):
    p=ROOT/path
    if not p.exists():
        if missing_is_error: return default, f'{path}:missing'
        return default, None
    try:
        text=p.read_text()
        if not text.strip():
            if empty_is_error: return default, f'{path}:empty'
            return default, None
        value=json.loads(text)
        if expected_type is not None and not isinstance(value, expected_type): return default, f'{path}:invalid_type'
        return value, None
    except Exception as e:
        return default, f'{path}:{type(e).__name__}'

def read_jsonl(path, limit=200):
    p=ROOT/path; rows=[]
    if not p.exists(): return rows
    for line in p.read_text(errors='ignore').splitlines()[-limit:]:
        if not line.strip(): continue
        try:
            row=json.loads(line)
        except Exception:
            continue
        if isinstance(row,dict): rows.append(row)
    return rows

def write_json(path, data):
    p=ROOT/path; p.parent.mkdir(parents=True, exist_ok=True)
    tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n'); tmp.replace(p)

def append_jsonl(path, data):
    p=ROOT/path; p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a') as f: f.write(json.dumps(data,sort_keys=True,separators=(',',':'))+'\n')

def http_json(url, timeout=12, headers=None, body=None):
    req=urllib.request.Request(url, data=body, headers=headers or {'User-Agent':'meteora-agent/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read().decode())

def source_result(name, fn):
    t=now_ms()
    try: return {'ok':True,'name':name,'ts_ms':t,'data':fn(),'age_seconds':0}
    except Exception as e: return {'ok':False,'name':name,'ts_ms':t,'error':type(e).__name__+': '+safe_error(e)[:240],'age_seconds':0}

def resolve_node_binary():
    found=shutil.which('node')
    if found: return found
    fallback=Path('/usr/local/bin/node')
    if fallback.is_file(): return str(fallback)
    raise RuntimeError('node_not_found: node not found in PATH or /usr/local/bin/node')

def rpc_call(method, params):
    rpc=os.getenv('SOLANA_RPC_URL','https://api.mainnet-beta.solana.com')
    body=json.dumps({'jsonrpc':'2.0','id':1,'method':method,'params':params}).encode()
    return http_json(rpc, body=body, headers={'Content-Type':'application/json'})

def _token_stats_market_data():
    # Binance Spot currently has no HYPEUSDT/HYPEUSDC market. Do not substitute
    # unrelated HYPER markets; use Jupiter's verified token stats for HYPE.
    rows=http_json(f'https://lite-api.jup.ag/tokens/v2/search?query={urllib.parse.quote(BASE_SYMBOL)}')
    if not isinstance(rows, list): raise RuntimeError('jupiter_token_stats_unexpected_shape')
    rec=next((r for r in rows if r.get('id')==BASE), None)
    if not rec: raise RuntimeError('verified_base_token_not_found_in_jupiter_stats')
    def stats(name): return rec.get(name) or {}
    s5, s1, s24 = stats('stats5m'), stats('stats1h'), stats('stats24h')
    vol5=float(s5.get('buyVolume') or 0)+float(s5.get('sellVolume') or 0)
    vol1=float(s1.get('buyVolume') or 0)+float(s1.get('sellVolume') or 0)
    vol24=float(s24.get('buyVolume') or 0)+float(s24.get('sellVolume') or 0)
    expected_5m_from_1h=vol1/12 if vol1 else 0
    return {
        'source':'jupiter_token_stats_no_binance_hype_spot',
        'symbol':BASE_SYMBOL,
        'price':float(rec.get('usdPrice') or 0),
        'price_returns_bps':{
            '5m': float(s5.get('priceChange') or 0)*100,
            '15m': None,
            '1h': float(s1.get('priceChange') or 0)*100,
            '24h': float(s24.get('priceChange') or 0)*100,
        },
        'volume_usd_5m':vol5,
        'volume_usd_1h':vol1,
        'volume_usd_24h':vol24,
        'volume_growth_ratio':(vol5/expected_5m_from_1h if expected_5m_from_1h else 0),
        'rsi':{}, 'macd':{},
        'organic_score':rec.get('organicScore'),
        'liquidity_usd':rec.get('liquidity'),
        'binance_note':'Binance Spot does not list HYPE; HYPER symbols are unrelated and intentionally ignored.'
    }

def _mean(values):
    return sum(values)/len(values) if values else None

def _pct(new, old):
    return pct_change(new, old) if old not in (None, 0) else None

def summarize_daily_htf(closes, fetched_at_ms, source='binance_usdm_futures'):
    closes=[float(v) for v in closes]
    coverage=len(closes); last=closes[-1] if closes else None
    def ret(days):
        return _pct(last, closes[-1-days]) if last is not None and coverage > days else None
    ma50=_mean(closes[-50:]) if coverage >= 50 else None
    ma50_then=_mean(closes[-70:-20]) if coverage >= 70 else None
    ma200=_mean(closes[-200:]) if coverage >= 200 else None
    high90=max(closes[-90:]) if coverage >= 90 else None
    daily_returns=[(b-a)/a*100.0 for a,b in zip(closes[-31:-1], closes[-30:]) if a]
    return {
        'source':source,
        'fetched_at_ms':fetched_at_ms,
        'coverage_days':coverage,
        'return_7d_pct':ret(7),
        'return_30d_pct':ret(30),
        'return_90d_pct':ret(90),
        'price_vs_ma50_pct':_pct(last, ma50) if ma50 is not None else None,
        'ma50_slope_20d_pct':_pct(ma50, ma50_then) if ma50_then is not None else None,
        'price_vs_ma200_pct':_pct(last, ma200) if ma200 is not None else None,
        'drawdown_from_90d_high_pct':_pct(last, high90) if high90 is not None else None,
        # Population stdev of the last 30 simple daily returns, in percent.
        # No annualization here; consumers decide whether/how to scale it.
        'realized_vol_30d_pct':statistics.pstdev(daily_returns) if len(daily_returns) == 30 else None,
    }

def fetch_daily_htf(endpoint, symbol, source):
    fetched_at=now_ms()
    q=urllib.parse.urlencode({'symbol':symbol,'interval':'1d','limit':'200'})
    klines=http_json(endpoint+'?'+q)
    return summarize_daily_htf([row[4] for row in klines], fetched_at, source)

def _cache_with_staleness(htf, now):
    if not isinstance(htf, dict): return None
    out=dict(htf)
    fetched=out.get('fetched_at_ms')
    try:
        if now-int(fetched) > HTF_STALE_MS: out['stale']=True
    except Exception:
        out['stale']=True
    return out

def cached_daily_htf(endpoint, symbol, source):
    now=now_ms()
    cache=load_json(HTF_CACHE_PATH, {})
    cached=cache.get('htf') if isinstance(cache, dict) else None
    fetched=(cache.get('fetched_at_ms') if isinstance(cache, dict) else None) or ((cached or {}).get('fetched_at_ms') if isinstance(cached, dict) else None)
    try:
        if isinstance(cached, dict) and fetched is not None and now-int(fetched) < HTF_REFRESH_MS:
            return _cache_with_staleness(cached, now)
    except Exception:
        pass
    try:
        htf=fetch_daily_htf(endpoint, symbol, source)
        write_json(HTF_CACHE_PATH, {'fetched_at_ms':htf['fetched_at_ms'], 'htf':htf})
        return htf
    except Exception:
        return _cache_with_staleness(cached, now) if isinstance(cached, dict) else None

def _collect_binance_perp(symbol):
    q=urllib.parse.urlencode({'symbol':symbol}); out={'lastFundingRate':None,'markPrice':None,'indexPrice':None,'nextFundingTime':None,'openInterest':None}
    try:
        premium=http_json('https://fapi.binance.com/fapi/v1/premiumIndex?'+q)
        out['lastFundingRate']=premium.get('lastFundingRate'); out['markPrice']=premium.get('markPrice'); out['indexPrice']=premium.get('indexPrice'); out['nextFundingTime']=premium.get('nextFundingTime')
    except Exception:
        pass
    try:
        oi=http_json('https://fapi.binance.com/fapi/v1/openInterest?'+q)
        out['openInterest']=oi.get('openInterest')
    except Exception:
        pass
    return out

def _derive_perp(bd):
    raw=(bd or {}).get('_perp') or {}
    mark=_float(raw.get('markPrice'), None); index=_float(raw.get('indexPrice'), None)
    basis_bps=round((mark-index)/index*1e4, 2) if mark is not None and index not in (None, 0) else None
    return {'funding_rate':_float(raw.get('lastFundingRate'), None),'next_funding_ms':_int_or_none(raw.get('nextFundingTime')),'basis_bps':basis_bps,'open_interest':_float(raw.get('openInterest'), None)}

def collect_binance():
    cfg=load_json(Path('config/trading_limits.json'), {})
    market_cfg=cfg.get('market_data') or {}
    symbol=(market_cfg.get('binance_symbol') or '').strip().upper()
    market=(market_cfg.get('binance_market') or 'spot').strip().lower()
    if symbol:
        futures=market in ('futures_usdm','usdm_futures','fapi','perp','perpetual')
        if futures:
            endpoint='https://fapi.binance.com/fapi/v1/klines'
            source='binance_usdm_futures'
        else:
            endpoint='https://api.binance.com/api/v3/klines'
            source='binance_spot'
        q=urllib.parse.urlencode({'symbol':symbol,'interval':'5m','limit':'96'})
        data=summarize_ohlcv(http_json(endpoint+'?'+q))
        data['source']=source; data['symbol']=symbol; data['market']=market; data['endpoint']=endpoint
        if futures: data['_perp']=_collect_binance_perp(symbol)
        data['htf']=cached_daily_htf(endpoint, symbol, source)
        return data
    return _token_stats_market_data()

def collect_pool_market():
    configured=set(load_json(Path('config/pools.json'), {'pools': DEFAULT_POOLS}).get('pools', DEFAULT_POOLS))
    data=http_json(f'https://api.dexscreener.com/latest/dex/tokens/{BASE}')
    out={}
    for row in data.get('pairs') or []:
        pair=row.get('pairAddress')
        if pair not in configured: continue
        base=(row.get('baseToken') or {}).get('address')
        quote=(row.get('quoteToken') or {}).get('address')
        if {base, quote} != {BASE, QUOTE}: continue
        volume=row.get('volume') or {}; txns=row.get('txns') or {}; liq=row.get('liquidity') or {}
        out[pair]={
            'pairAddress':pair,
            'priceUsd':row.get('priceUsd'),
            'volume_usd_m5':float(volume.get('m5') or 0),
            'volume_usd_h1':float(volume.get('h1') or 0),
            'volume_usd_h6':float(volume.get('h6') or 0),
            'volume_usd_h24':float(volume.get('h24') or 0),
            'liquidity_usd':float(liq.get('usd') or 0),
            'txns':txns,
            'url':row.get('url'),
            'source':'dexscreener'
        }
    if not out:
        raise RuntimeError('no_configured_hype_usdc_pool_market_data')
    return out

def route_share_from_probes(probes, allowed_pools):
    allowed=set(allowed_pools or []); counts={}; n_ok=0
    for probe in probes or []:
        route=(probe or {}).get('routePlan') if isinstance(probe, dict) else None
        if not isinstance(route, list) or not route: continue
        n_ok += 1
        for pool in {(((leg.get('swapInfo') if isinstance(leg, dict) else {}) or {}).get('ammKey')) for leg in route} & allowed:
            counts[pool]=counts.get(pool,0)+1
    return ({pool:count/n_ok for pool,count in counts.items()}, n_ok) if n_ok else ({}, 0)

def collect_jupiter():
    errors=[]
    amount=str(10**BASE_DECIMALS)
    for base in ['https://quote-api.jup.ag/v6/quote', 'https://lite-api.jup.ag/swap/v1/quote']:
        try:
            q=urllib.parse.urlencode({'inputMint':BASE,'outputMint':QUOTE,'amount':amount,'slippageBps':'50'})
            quote=http_json(base+'?'+q); out=float(quote.get('outAmount',0))/1_000_000
            probes=[]
            for input_mint, output_mint, raw in [(QUOTE,BASE,250*10**6),(QUOTE,BASE,2500*10**6),(BASE,QUOTE,1*10**BASE_DECIMALS),(BASE,QUOTE,35*10**BASE_DECIMALS)]:
                try:
                    pq=urllib.parse.urlencode({'inputMint':input_mint,'outputMint':output_mint,'amount':str(raw),'slippageBps':'50','dexes':'Meteora DLMM','onlyDirectRoutes':'true'})
                    probes.append(http_json(base+'?'+pq))
                except Exception: pass
            route_share, route_probe_count=route_share_from_probes(probes, load_json(Path('config/pools.json'), {'pools': DEFAULT_POOLS}).get('pools', DEFAULT_POOLS))
            top_route_pool=max(({'pool':pool,'share':share} for pool,share in route_share.items()), key=lambda row:row['share'], default=None)
            return {'quote_base_usdc':out,'quote_hype_usdc':out,'route_count':len(quote.get('routePlan') or []),'price_impact_pct':quote.get('priceImpactPct'),'contextSlot':quote.get('contextSlot'), 'endpoint': base, 'input_mint': BASE, 'output_mint': QUOTE, 'route_share':route_share, 'route_probe_count':route_probe_count, 'top_route_pool':top_route_pool}
        except Exception as e: errors.append(type(e).__name__+': '+safe_error(e)[:80])
    try:
        price=http_json('https://lite-api.jup.ag/price/v3?ids='+BASE); rec=price.get(BASE) or {}
        value=float(rec.get('usdPrice') or rec.get('price'))
        return {'quote_base_usdc': value, 'quote_hype_usdc': value, 'route_count': None, 'price_endpoint': True, 'input_mint': BASE, 'output_mint': QUOTE}
    except Exception as e: errors.append(type(e).__name__+': '+safe_error(e)[:80])
    raise RuntimeError('; '.join(errors))

def collect_rpc_wallet():
    pub=os.getenv('SOLANA_PUBLIC_KEY'); data={'public_key_present':bool(pub)}
    if not pub: raise RuntimeError('missing_public_key_for_wallet_read')
    bal=rpc_call('getBalance',[pub, {'commitment':'confirmed'}]); data['sol_balance']=bal.get('result',{}).get('value',0)/1_000_000_000
    def token_balance(mint, decimals):
        toks=rpc_call('getTokenAccountsByOwner',[pub, {'mint':mint}, {'encoding':'jsonParsed','commitment':'confirmed'}])
        raw=0
        for row in toks.get('result',{}).get('value',[]) or []:
            amt=row.get('account',{}).get('data',{}).get('parsed',{}).get('info',{}).get('tokenAmount',{})
            raw += int(amt.get('amount') or 0)
        return raw/(10**decimals)
    data['usdc_balance']=token_balance(QUOTE, 6)
    data['base_balance']=token_balance(BASE, BASE_DECIMALS)
    data['hype_balance']=data['base_balance']
    return data

def _allowed_mints(limits):
    allowed=(((limits or {}).get('universe') or {}).get('allowed_mints') or {})
    return {v for v in allowed.values() if isinstance(v,str) and v}

def _noncore_position_pools(authoritative_positions, allowed_mints):
    out=[]
    for pos in authoritative_positions or []:
        if not isinstance(pos, dict): continue
        pool=pos.get('pool')
        token_x=pos.get('tokenXMint') or ((pos.get('tokenX') or {}).get('mint') if isinstance(pos.get('tokenX'), dict) else None)
        token_y=pos.get('tokenYMint') or ((pos.get('tokenY') or {}).get('mint') if isinstance(pos.get('tokenY'), dict) else None)
        noncore=(token_x and token_x not in allowed_mints) or (token_y and token_y not in allowed_mints)
        if pool and noncore and pool not in out:
            out.append(pool)
    return out

def _watchlist_pool_address(row):
    if not isinstance(row, dict): return None
    if 'quote_mint' in row and row.get('quote_mint') != QUOTE:
        return None
    pool=row.get('pool')
    if isinstance(pool, str) and POOL_ADDRESS_RE.fullmatch(pool):
        return pool
    return None

def _watchlist_qualified_rows(data):
    if not isinstance(data, dict) or not isinstance(data.get('qualified'), list):
        return []
    return [row for row in data.get('qualified') or [] if isinstance(row, dict) and isinstance(row.get('pool'), str)]

def _midcap_watchlist_pools(now=None):
    p=ROOT/MIDCAP_WATCHLIST_PATH
    if not p.exists(): return [], None
    try:
        data=json.loads(p.read_text())
    except Exception as e:
        return [], {'status':'unreadable','path':str(MIDCAP_WATCHLIST_PATH),'error':type(e).__name__}
    generated=_valid_until_ms(data.get('generated_at_ms') if isinstance(data,dict) else None)
    tick=now_ms() if now is None else now
    if generated is None:
        return [], {'status':'unreadable','path':str(MIDCAP_WATCHLIST_PATH),'error':'missing_generated_at_ms'}
    age=tick-generated
    if age < 0 or age > MIDCAP_WATCHLIST_FRESH_MS:
        return [], {'status':'stale','path':str(MIDCAP_WATCHLIST_PATH),'generated_at_ms':int(generated),'age_ms':int(age)}
    pools=[]
    for row in _watchlist_qualified_rows(data):
        pool=_watchlist_pool_address(row)
        if pool and pool not in pools:
            pools.append(pool)
        if len(pools) >= MAX_MIDCAP_WATCHLIST_POOLS:
            break
    return pools, {'status':'fresh','path':str(MIDCAP_WATCHLIST_PATH),'generated_at_ms':int(generated),'qualified_pools_used':len(pools)}

def noncore_pool_plan(authoritative_positions, limits, now=None):
    allowed=_allowed_mints(limits) or {BASE, QUOTE}
    pools=_noncore_position_pools(authoritative_positions, allowed)
    watch_pools, note=_midcap_watchlist_pools(now)
    for pool in watch_pools:
        if pool not in pools:
            pools.append(pool)
    return pools, note

def collect_meteora(extra_pools=None):
    if not os.getenv('SOLANA_PUBLIC_KEY'): raise RuntimeError('missing_public_key_for_position_read')
    pools=load_json(Path('config/pools.json'), {'pools': DEFAULT_POOLS}).get('pools', DEFAULT_POOLS)
    configured=list(pools)
    for pool in extra_pools or []:
        if pool and pool not in pools:
            pools.append(pool)
    extra_set=set(pools)-set(configured)
    env={k:v for k,v in os.environ.items() if k not in FORBIDDEN_ENV}
    cp=subprocess.run([resolve_node_binary(), str(ROOT/'scripts/meteora_pool_snapshot.cjs'), ','.join(pools), os.getenv('SOLANA_PUBLIC_KEY','')], cwd=ROOT, env=env, text=True, capture_output=True, timeout=60)
    if cp.returncode: raise RuntimeError(safe_error(cp.stderr or cp.stdout)[:300])
    data=json.loads(cp.stdout)['data']
    bad=[]
    for row in data:
        pool=row.get('pool')
        if pool in extra_set:
            row['_non_core_pool']=True
            continue
        if row.get('error'): bad.append({'pool':pool,'error':row.get('error')})
        if (row.get('tokenX') or {}).get('decimals') is None or (row.get('tokenY') or {}).get('decimals') is None:
            bad.append({'pool':pool,'error':'missing_mint_decimals'})
        if (row.get('activeBin') or {}).get('binId') is None:
            bad.append({'pool':pool,'error':'missing_active_bin'})
        reserves=row.get('reserves') or {}
        if (reserves.get('xAmount') or {}).get('error') or (reserves.get('yAmount') or {}).get('error'):
            bad.append({'pool':pool,'error':'incomplete_reserve_read'})
        for pos in row.get('positions') or []:
            if pos.get('error'): bad.append({'pool':pool,'error':pos.get('error')})
    if bad: raise RuntimeError('incomplete_meteora_pool_read:'+json.dumps(bad)[:180])
    return data

def ui(raw, decimals):
    try: return int(raw or 0)/(10**int(decimals))
    except Exception: return 0.0

def pair_ok(pool): return {pool.get('tokenX',{}).get('mint'), pool.get('tokenY',{}).get('mint')} == {BASE, QUOTE}

def supported_pool(pool):
    tx=pool.get('tokenX',{}).get('mint'); ty=pool.get('tokenY',{}).get('mint')
    return ty == QUOTE and tx is not None

def _position_pools(rows):
    return {p.get('pool') for p in (rows or []) if isinstance(p, dict) and p.get('pool')}

def _core_pair_errors(pair_errors, protected_pools=None):
    protected=set(protected_pools or [])
    return [e for e in (pair_errors or []) if isinstance(e, dict) and (not e.get('non_core') or e.get('pool') in protected)]

def core_pair_errors(derived):
    d=derived or {}
    protected=_position_pools(d.get('authoritative_positions')) | _position_pools(d.get('positions'))
    return _core_pair_errors(d.get('pair_errors'), protected)

def pool_token_prices(pool, base_price):
    tx=pool.get('tokenX',{}); ty=pool.get('tokenY',{}); active=pool.get('activeBin') or {}
    prices={}
    if tx.get('mint')==QUOTE: prices[tx.get('mint')]=1.0
    if ty.get('mint')==QUOTE: prices[ty.get('mint')]=1.0
    if tx.get('mint')==BASE and base_price: prices[tx.get('mint')]=float(base_price)
    if ty.get('mint')==BASE and base_price: prices[ty.get('mint')]=float(base_price)
    active_price=_float(active.get('price'), None)
    if active_price and active_price > 0:
        if ty.get('mint') in prices and tx.get('mint') not in prices:
            prices[tx.get('mint')]=active_price*prices[ty.get('mint')]
        if tx.get('mint') in prices and ty.get('mint') not in prices:
            prices[ty.get('mint')]=prices[tx.get('mint')]/active_price
    return prices

def token_values(pool, pos, base_price):
    tx=pool.get('tokenX',{}); ty=pool.get('tokenY',{})
    x_ui=ui(pos.get('totalXAmount'), tx.get('decimals')); y_ui=ui(pos.get('totalYAmount'), ty.get('decimals'))
    fx_ui=ui(pos.get('feeX'), tx.get('decimals')); fy_ui=ui(pos.get('feeY'), ty.get('decimals'))
    prices=pool_token_prices(pool, base_price)
    def val(mint, amount): return amount*(prices.get(mint) or 0)
    return {'tokenX_ui':x_ui,'tokenY_ui':y_ui,'feeX_ui':fx_ui,'feeY_ui':fy_ui,'value_usd':val(tx.get('mint'), x_ui)+val(ty.get('mint'), y_ui),'claimable_fee_usd':val(tx.get('mint'), fx_ui)+val(ty.get('mint'), fy_ui)}

def previous_positions(rows): return {p.get('position'):p for p in (rows or [])}

def _float(value, default=0.0):
    try: return float(value)
    except Exception: return default

def _number(value):
    return not isinstance(value, bool) and isinstance(value, (int, float))

def _int_or_none(value):
    try:
        if value is None: return None
        return int(value)
    except Exception:
        return None

def active_liquidity_state(pos, active, lb, ub):
    nl=_int_or_none(pos.get('nonzeroLiquidityLowerBinId'))
    nu=_int_or_none(pos.get('nonzeroLiquidityUpperBinId'))
    active_liq=pos.get('activeBinHasPositionLiquidity')
    formal_in=isinstance(active,int) and isinstance(lb,int) and isinstance(ub,int) and lb <= active <= ub
    formal_out=isinstance(active,int) and isinstance(lb,int) and isinstance(ub,int) and (active < lb or active > ub)
    inactive=bool(formal_in and active_liq is False)
    liquidity_edge_pct=None
    inactive_direction=None
    if isinstance(active,int) and isinstance(nl,int) and isinstance(nu,int):
        if nl <= active <= nu and nu > nl:
            liquidity_edge_pct=min(active-nl, nu-active)/(nu-nl)*100
        elif active > nu:
            inactive_direction='active_above_owned_liquidity'
        elif active < nl:
            inactive_direction='active_below_owned_liquidity'
    return {
        'formally_in_range': formal_in,
        'formally_out_of_range': formal_out,
        # Backward-compatible aliases used by existing decision code/logs.
        'in_range': formal_in,
        'out_of_range': formal_out,
        'activeBinHasPositionLiquidity': active_liq,
        'active_liquidity_in_range': bool(active_liq) if active_liq is not None else None,
        'inactive_at_active_bin': inactive,
        'economically_out_of_range': bool(formal_out or inactive),
        'nonzeroLiquidityLowerBinId': nl,
        'nonzeroLiquidityUpperBinId': nu,
        'nonzeroLiquidityBinCount': pos.get('nonzeroLiquidityBinCount'),
        'activeBinPositionLiquidity': pos.get('activeBinPositionLiquidity'),
        'activeBinPositionXAmount': pos.get('activeBinPositionXAmount'),
        'activeBinPositionYAmount': pos.get('activeBinPositionYAmount'),
        'activeLiquidityEdgePct': liquidity_edge_pct,
        'inactive_direction': inactive_direction,
    }

def enrich_meteora(sources, base_price, authoritative_positions, complete_owner_read):
    data=(sources.get('meteora') or {}).get('data') or []
    pool_market=(sources.get('pool_market') or {}).get('data') or {}
    prev_pos=previous_positions(authoritative_positions)
    authoritative_pools=_position_pools(authoritative_positions)
    positions=[]; pools=[]; pair_errors=[]
    for pool in data:
        non_core=bool(pool.get('_non_core_pool'))
        if pool.get('error'):
            err={'pool':pool.get('pool'),'error':pool.get('error')}
            if non_core: err['non_core']=True
            pair_errors.append(err)
            continue
        ok=pair_ok(pool) or (non_core and supported_pool(pool))
        if not ok:
            err={'pool':pool.get('pool'),'tokenX':pool.get('tokenX'),'tokenY':pool.get('tokenY')}
            if non_core: err['non_core']=True
            pair_errors.append(err)
        active_bin=pool.get('activeBin') or {}; active=active_bin.get('binId'); tx=pool.get('tokenX',{}); ty=pool.get('tokenY',{})
        active_price=_float(active_bin.get('price'), None)
        if non_core and ok and (active_price is None or active_price <= 0):
            pair_errors.append({'pool':pool.get('pool'),'error':'missing_active_bin_price','non_core':True})
        if non_core and ok and (tx.get('decimals') is None or ty.get('decimals') is None):
            pair_errors.append({'pool':pool.get('pool'),'error':'missing_mint_decimals','non_core':True})
            ok=False
        reserve_x=(pool.get('reserves') or {}).get('xAmount') or {}; reserve_y=(pool.get('reserves') or {}).get('yAmount') or {}
        prices=pool_token_prices(pool, base_price)
        tvl=(ui(reserve_x.get('raw'), tx.get('decimals')) * (prices.get(tx.get('mint')) or 0)) + (ui(reserve_y.get('raw'), ty.get('decimals')) * (prices.get(ty.get('mint')) or 0))
        active_bin_depth_usd=None if active_bin.get('xAmount') is None or active_bin.get('yAmount') is None or tx.get('decimals') is None or ty.get('decimals') is None else (ui(active_bin.get('xAmount'), tx.get('decimals')) * (prices.get(tx.get('mint')) or 0)) + (ui(active_bin.get('yAmount'), ty.get('decimals')) * (prices.get(ty.get('mint')) or 0))
        market=pool_market.get(pool.get('pool')) or {}
        fee_info=pool.get('feeInfo') or {}
        total_fee_pct=_float(pool.get('dynamicFee'), _float(fee_info.get('baseFeeRatePercentage')))
        protocol_pct=_float(fee_info.get('protocolFeePercentage'))
        lp_fee_rate=max(total_fee_pct, 0.0)/100.0 * max(0.0, 1.0 - protocol_pct/100.0)
        volume_m5=_float(market.get('volume_usd_m5'))
        volume_h1=_float(market.get('volume_usd_h1'))
        # Prefer last-5m fee velocity when there was recent flow; otherwise use the 1h pace
        # so flat wallets still see opportunity-level fee generation for quiet current bins.
        fee_velocity_m5_usd_per_hour=volume_m5 * lp_fee_rate * 12.0
        fee_velocity_h1_usd_per_hour=volume_h1 * lp_fee_rate
        fee_velocity_usd_per_hour=fee_velocity_m5_usd_per_hour if volume_m5 > 0 else fee_velocity_h1_usd_per_hour
        fee_apr_estimate=(fee_velocity_usd_per_hour * 24 * 365 / tvl) if tvl else None
        pools.append({'pool':pool.get('pool'),'pair_ok':ok,'non_core':non_core,'tokenX':tx,'tokenY':ty,'binStep':pool.get('binStep'),'activeBin':pool.get('activeBin'),'tvl_usd':tvl,'active_bin_depth_usd':active_bin_depth_usd,'feeInfo':fee_info,'dynamicFee':pool.get('dynamicFee'),'pool_market':market,'estimated_lp_fee_rate':lp_fee_rate,'fee_velocity_m5_usd_per_hour':fee_velocity_m5_usd_per_hour,'fee_velocity_h1_usd_per_hour':fee_velocity_h1_usd_per_hour,'fee_velocity_usd_per_hour':fee_velocity_usd_per_hour,'fee_per_dollar_per_hour':(fee_velocity_usd_per_hour / tvl) if fee_velocity_usd_per_hour is not None and tvl and tvl > 0 else None,'fee_apr_estimate':fee_apr_estimate})
        if not ok: continue
        for pos in pool.get('positions') or []:
            if non_core and pos.get('error'):
                pair_errors.append({'pool':pool.get('pool'),'error':'position_read_error','non_core':True})
                continue
            lb=pos.get('lowerBinId'); ub=pos.get('upperBinId')
            state=active_liquidity_state(pos, active, lb, ub)
            bin_step=_float(pool.get('binStep')); edge_pct=min(active-lb, ub-active)/(ub-lb)*100 if state['formally_in_range'] and ub>lb else None; edge_distance_bps=min(active-lb, ub-active)*bin_step if state['formally_in_range'] and ub>lb and bin_step else None
            vals=token_values(pool,pos,base_price); old=prev_pos.get(pos.get('publicKey'), {})
            positions.append({'pool':pool.get('pool'),'position':pos.get('publicKey'),'non_core':non_core,'tokenXMint':tx.get('mint'),'tokenYMint':ty.get('mint'),'tokenXDecimals':tx.get('decimals'),'tokenYDecimals':ty.get('decimals'),'activeBinId':active,'lowerBinId':lb,'upperBinId':ub, **state, 'newly_out_of_range':bool(state['formally_out_of_range'] and not old.get('out_of_range')),'newly_inactive_at_active_bin':bool(state['inactive_at_active_bin'] and not old.get('inactive_at_active_bin')),'edge_pct':edge_pct,'edge_distance_bps':edge_distance_bps,'totalXAmount':pos.get('totalXAmount'),'totalYAmount':pos.get('totalYAmount'),'feeX':pos.get('feeX'),'feeY':pos.get('feeY'), **vals,'claimable_fee_delta_usd':(vals['claimable_fee_usd']-float(old.get('claimable_fee_usd') or 0)) if old else None,'value_delta_usd':(vals['value_usd']-float(old.get('value_usd') or 0)) if old else None,'source_ts_ms':pool.get('ts_ms')})
    closed=[]; close_event_ids=[]; current_ids={p['position'] for p in positions}
    seen=load_json(Path('state/close_events_seen.json'), [])
    if complete_owner_read and not _core_pair_errors(pair_errors, authoritative_pools | _position_pools(positions)):
        for pid, old in prev_pos.items():
            ident=f"{old.get('pool')}:{pid}"
            if pid and pid not in current_ids and ident not in seen:
                closed.append(old); close_event_ids.append(ident)
    return pools, positions, closed, pair_errors, close_event_ids

def mark_close_events_seen(event_ids):
    if not event_ids: return
    seen=load_json(Path('state/close_events_seen.json'), []) or []
    merged=seen+[event_id for event_id in event_ids if event_id not in seen]
    write_json(Path('state/close_events_seen.json'), merged[-200:])

def add_histories(packet, prev_packet):
    prevd=(prev_packet or {}).get('derived') or {}; d=packet['derived']; old_hist=prevd.get('short_history') or {}
    perp=(d.get('market') or {}).get('perp') or {}
    core_pools=[p for p in d.get('pools',[]) if not p.get('non_core')]
    d['short_history']={'base_price_usd':(old_hist.get('base_price_usd') or old_hist.get('sol_price_usd') or [])[-11:]+[d.get('base_price_usd')],'tvl_usd':(old_hist.get('tvl_usd') or [])[-11:]+[sum(p.get('tvl_usd') or 0 for p in core_pools)],'claimable_fee_usd':(old_hist.get('claimable_fee_usd') or [])[-11:]+[sum(p.get('claimable_fee_usd') or 0 for p in d.get('positions',[]))],'open_interest':(old_hist.get('open_interest') or [])[-11:]+[perp.get('open_interest')],'funding_rate':(old_hist.get('funding_rate') or [])[-11:]+[perp.get('funding_rate')]}
    prev_ts=(prev_packet or {}).get('ts_ms'); dt=max((packet['ts_ms']-prev_ts)/1000,1) if prev_ts else None
    for pos in d.get('positions',[]) or []:
        delta=pos.get('claimable_fee_delta_usd')
        pos['position_fee_velocity_usd_per_hour']=(float(delta)/dt*3600 if dt and delta is not None else None)
    position_fees=sum(p.get('claimable_fee_delta_usd') or 0 for p in d.get('positions',[]))
    pool_fee_velocity=sum(p.get('fee_velocity_usd_per_hour') or 0 for p in core_pools if p.get('pair_ok'))
    top_pool=max((p for p in core_pools if p.get('pair_ok')), key=lambda p:p.get('fee_velocity_usd_per_hour') or 0, default=None)
    best_pool=max((p for p in core_pools if p.get('pair_ok') and p.get('fee_per_dollar_per_hour') is not None), key=lambda p:p.get('fee_per_dollar_per_hour') or 0, default=None)
    d['fee_generation']={
        'claimable_fee_delta_usd':position_fees,
        'position_fee_velocity_usd_per_hour':(position_fees/dt*3600 if dt else None),
        'pool_fee_velocity_usd_per_hour':pool_fee_velocity,
        'fee_velocity_usd_per_hour':pool_fee_velocity,
        'top_fee_pool':({'pool':top_pool.get('pool'),'fee_velocity_usd_per_hour':top_pool.get('fee_velocity_usd_per_hour'),'fee_per_dollar_per_hour':top_pool.get('fee_per_dollar_per_hour'),'fee_apr_estimate':top_pool.get('fee_apr_estimate'),'volume_usd_m5':(top_pool.get('pool_market') or {}).get('volume_usd_m5'),'volume_usd_h1':(top_pool.get('pool_market') or {}).get('volume_usd_h1'),'dynamicFee':top_pool.get('dynamicFee')} if top_pool else None),
        'best_per_dollar_pool':({'pool':best_pool.get('pool'),'fee_per_dollar_per_hour':best_pool.get('fee_per_dollar_per_hour'),'fee_velocity_usd_per_hour':best_pool.get('fee_velocity_usd_per_hour'),'tvl_usd':best_pool.get('tvl_usd')} if best_pool else None),
        'jupiter_top_route_pool':({**(d.get('jupiter') or {}).get('top_route_pool'), 'route_probe_count':(d.get('jupiter') or {}).get('route_probe_count')} if (d.get('jupiter') or {}).get('top_route_pool') else None),
        'source':'pool_volume_x_dlmm_fee_rate'
    }
    d['fee_generation']['fee_velocity_change_pct']=pct_change(d['fee_generation']['fee_velocity_usd_per_hour'], ((prevd.get('fee_generation') or {}).get('fee_velocity_usd_per_hour')))

def derived_inventory(wallet, positions, hype_price):
    usdc=float((wallet or {}).get('usdc_balance') or 0); hype=float((wallet or {}).get('hype_balance') or 0)
    price=float(hype_price or 0); wallet_hype_usd=hype*price if price>0 else 0.0
    pos_hype_usd=sum(float(p.get('tokenX_ui') or 0)*price for p in (positions or []) if p.get('tokenXMint') == BASE or (p.get('tokenXMint') is None and not p.get('non_core'))) if price>0 else 0.0
    pos_usdc_usd=sum(float(p.get('tokenY_ui') or 0) for p in (positions or []))
    hype_exposure_usd=wallet_hype_usd+pos_hype_usd; usdc_exposure_usd=usdc+pos_usdc_usd
    pos_value=sum(float(p.get('value_usd') or 0) for p in (positions or []))
    claimable=sum(float(p.get('claimable_fee_usd') or 0) for p in (positions or []))
    total_usd=usdc+wallet_hype_usd+pos_value+claimable
    hype_share_pct=round(100*hype_exposure_usd/total_usd, 2) if total_usd>0 else 0
    return {'hype_exposure_usd':round(hype_exposure_usd,4),'usdc_exposure_usd':round(usdc_exposure_usd,4),'hype_share_pct':hype_share_pct,'inventory_gap_pct':round(100-hype_share_pct,2)}

def derive_packet(sources, authoritative_positions):
    bd=sources.get('market_data',{}).get('data') if sources.get('market_data',{}).get('ok') else {}; jd=sources.get('jupiter',{}).get('data') if sources.get('jupiter',{}).get('ok') else {}
    price_b=bd.get('price') if bd else None; price_j=jd.get('quote_base_usdc') if jd else None
    base_price=price_j or price_b; complete=sources.get('meteora',{}).get('ok') and sources.get('rpc_wallet_public',{}).get('ok')
    pools, positions, closed, pair_errors, close_event_ids=enrich_meteora(sources, base_price, authoritative_positions, bool(complete))
    wallet=sources.get('rpc_wallet_public',{}).get('data')
    market=dict(bd) if bd else {}; market.pop('_perp', None); market['perp']=_derive_perp(bd)
    return {'base_symbol':BASE_SYMBOL,'quote_symbol':QUOTE_SYMBOL,'pair':PAIR,'base_price_usd':base_price,'hype_price_usd':base_price,'price_source_disagreement_bps':abs(bps_change(price_j, price_b) or 0) if price_b and price_j else None,'market':market,'jupiter':jd,'pools':pools,'positions':positions,'closed_positions':closed,'close_event_ids':close_event_ids,'pair_errors':pair_errors,'authoritative_positions':authoritative_positions if isinstance(authoritative_positions, list) else [],'wallet':wallet,'position_read_complete':bool(complete),'inventory':derived_inventory(wallet, positions, base_price)}

def validate_policy(policy):
    if not all(k in policy for k in ['schema_version','enabled_conditions','cooldown_seconds']): raise ValueError('missing required wake policy fields')
    if not isinstance(policy['enabled_conditions'], list): raise ValueError('enabled_conditions must be list')
    unknown=set(policy['enabled_conditions'])-IMPLEMENTED_CONDITIONS
    if unknown: raise ValueError('unknown enabled conditions: '+','.join(sorted(unknown)))
    if int(policy.get('persistent_cooldown_max_multiplier',8) or 8) < 1: raise ValueError('invalid persistent cooldown max multiplier')
    if policy.get('cooldown_seconds',0) < 0: raise ValueError('negative cooldown')
    for key,value in ENTRY_OPPORTUNITY_DEFAULTS.items(): policy.setdefault(key,value)
    return policy

def load_policy():
    cfg=load_json(Path('config/wake_conditions.json'), None); lkg=load_json(Path('state/wake_conditions.last_good.json'), None)
    try: policy=validate_policy(cfg); write_json(Path('state/wake_conditions.last_good.json'), policy); return policy, None
    except Exception as e:
        try:
            if lkg: return validate_policy(lkg), 'invalid_config_fallback: '+str(e)
        except Exception as lkg_error:
            safe={'schema_version':1,'enabled_conditions':['emergency_stop','stale_or_disagreeing_data','pending_transaction'],'cooldown_seconds':0,'stale_data_wakes':True,'pending_tx_wakes':True}
            return safe, 'invalid_config_and_last_good_using_safe_defaults: '+str(e)+'; '+str(lkg_error)
        safe={'schema_version':1,'enabled_conditions':['emergency_stop','stale_or_disagreeing_data','pending_transaction'],'cooldown_seconds':0,'stale_data_wakes':True,'pending_tx_wakes':True}
        return safe, 'invalid_config_using_safe_defaults: '+str(e)

def magnitude_severity(value, threshold, base='medium'):
    # Escalation ladder: >=3x threshold is a materially louder signal than the
    # one that started a cooldown, so it gets a higher tier (and with the tier
    # in the cooldown fingerprint, a fresh immediate wake).
    try:
        if threshold and abs(float(value)) >= 3*abs(float(threshold)): return 'high'
    except Exception:
        pass
    return base

def track_invalidation_breaches(positions, now_ms, limits=None):
    registry=load_json(Path('state/invalidation_registry.json'), {})
    enforcement_cfg=((limits or {}).get('invalidation_enforcement') or {})
    try:
        min_fee_velocity=float(enforcement_cfg.get('min_position_fee_velocity_usd_per_hour') or DEFAULT_MIN_POSITION_FEE_VELOCITY_USD_PER_HOUR)
    except Exception:
        min_fee_velocity=DEFAULT_MIN_POSITION_FEE_VELOCITY_USD_PER_HOUR
    changed=False; reasons=[]; active={p.get('position'): p for p in (positions or []) if p.get('position')}
    for pos_addr, pos in active.items():
        entry=registry.get(pos_addr)
        if entry is None:
            entry={}; registry[pos_addr]=entry; changed=True
        max_hours=float(entry.get('max_econ_oor_hours') or DEFAULT_MAX_ECON_OOR_HOURS)
        if pos.get('economically_out_of_range'):
            if not entry.get('econ_oor_since_ms'):
                entry['econ_oor_since_ms']=now_ms; changed=True
            hours=(now_ms-int(entry['econ_oor_since_ms']))/3600000.0
            if hours >= max_hours:
                newly_breached=not entry.get('breached_ms')
                if newly_breached:
                    entry['breached_ms']=now_ms; changed=True
                reasons.append({'code':'invalidation_breach','position':pos_addr,'pool':pos.get('pool'),'hours_breached':round(hours,2),'severity':'high','cooldown_exempt':newly_breached})
        elif entry.get('econ_oor_since_ms') is not None:
            del entry['econ_oor_since_ms']; changed=True
            if entry.get('breached_ms') is not None:
                del entry['breached_ms']; changed=True
        velocity=pos.get('position_fee_velocity_usd_per_hour')
        if velocity is not None:
            try:
                velocity=float(velocity)
            except Exception:
                continue
            if velocity < min_fee_velocity:
                if not entry.get('low_velocity_since_ms'):
                    entry['low_velocity_since_ms']=now_ms; changed=True
            elif entry.get('low_velocity_since_ms') is not None:
                del entry['low_velocity_since_ms']; changed=True
    return reasons, registry if changed else None

def persist_invalidation_registry(registry):
    if registry is not None: write_json(Path('state/invalidation_registry.json'), registry)

def scheduled_review_guard(packet, limits, external_state=True):
    d=packet.get('derived') or {}
    stale=[name for name,src in (packet.get('sources') or {}).items() if not src.get('ok') or src.get('age_seconds',0)>limits.get('max_data_age_seconds',180)]
    sources_ok=all(src.get('ok') for src in (packet.get('sources') or {}).values()) and not stale
    dis=d.get('price_source_disagreement_bps')
    dis_ok=dis is None or dis <= limits.get('max_source_price_disagreement_bps',75)
    pending_ok=True
    if external_state:
        pending,pending_error=load_json_checked(Path('state/pending_transactions.json'), [], expected_type=list, empty_is_error=True, missing_is_error=True)
        if pending_error:
            pending_ok=False
        else:
            new_pending=[p for p in pending if isinstance(p,dict) and p.get('status') in ACTIVE_PENDING_STATUSES]
            pending_ok=len([p for p in new_pending if not p.get('manual_review_required')])==0
    return sources_ok and dis_ok and not core_pair_errors(d) and pending_ok

def _valid_until_ms(value):
    if value is None: return None
    if isinstance(value,(int,float)):
        v=float(value)
        return v*1000 if v < 10_000_000_000 else v
    if isinstance(value,str):
        text=value.strip()
        if not text: return None
        try:
            v=float(text)
            return v*1000 if v < 10_000_000_000 else v
        except Exception:
            pass
        try:
            dt=datetime.datetime.fromisoformat(text.replace('Z','+00:00'))
            if dt.tzinfo is None: dt=dt.replace(tzinfo=datetime.timezone.utc)
            return dt.timestamp()*1000
        except Exception:
            return None
    return None

def market_posture_regime(now):
    posture=load_json(Path('research/market_posture.json'), {})
    if not isinstance(posture,dict): return None
    valid_until=_valid_until_ms(posture.get('valid_until_ms') or posture.get('valid_until') or posture.get('expires_at_ms') or posture.get('expires_at'))
    if valid_until is None or valid_until < now: return None
    nested=posture.get('posture') if isinstance(posture.get('posture'),dict) else {}
    regime=posture.get('regime') or posture.get('market_regime') or nested.get('regime')
    return str(regime).strip().lower() if regime is not None else None

def entry_opportunity_margin(policy, now):
    regime=market_posture_regime(now)
    if regime == 'bear': return _float(policy.get('entry_opportunity_margin_bear'), 2.5), 'bear'
    return _float(policy.get('entry_opportunity_margin_neutral'), 1.5), 'neutral'

def entry_opportunity_reason(packet, policy, limits, now):
    d=packet.get('derived') or {}; wallet=(d.get('wallet') or {}).get('usdc_balance')
    if wallet is None: return None
    idle_usd=_float(wallet, 0.0); max_usd=_float(limits.get('max_usd_per_position'), 250.0)
    if idle_usd <= 0 or max_usd <= 0: return None
    candidate_usd=min(idle_usd, max_usd)
    min_usd=_float(policy.get('entry_opportunity_min_usd'), ENTRY_OPPORTUNITY_DEFAULTS['entry_opportunity_min_usd'])
    if candidate_usd < min_usd: return None
    ref_pct=_float(policy.get('entry_opportunity_reference_range_pct'), ENTRY_OPPORTUNITY_DEFAULTS['entry_opportunity_reference_range_pct'])
    horizon=_float(policy.get('entry_opportunity_horizon_hours'), ENTRY_OPPORTUNITY_DEFAULTS['entry_opportunity_horizon_hours'])
    if ref_pct <= 0 or horizon <= 0: return None
    best=None
    for pool in d.get('pools') or []:
        if not pool.get('pair_ok'): continue
        fee_velocity=_float(pool.get('fee_velocity_usd_per_hour'), 0.0); depth=_float(pool.get('active_bin_depth_usd'), 0.0); bin_step=_float(pool.get('binStep'), 0.0)
        if fee_velocity <= 0 or depth <= 0 or bin_step <= 0: continue
        width_bins=max(1, round(ref_pct*100.0/bin_step))*2+1
        pos_per_bin=candidate_usd/width_bins
        expected_fee_h=fee_velocity*pos_per_bin/(depth+pos_per_bin)
        row={'pool':pool.get('pool'),'fee_velocity_usd_per_hour':fee_velocity,'active_bin_depth_usd':depth,'binStep':bin_step,'width_bins':width_bins,'pos_per_bin':pos_per_bin,'expected_fee_h':expected_fee_h}
        if best is None or row['expected_fee_h'] > best['expected_fee_h']: best=row
    if not best: return None
    htf=(d.get('market') or {}).get('htf') or {}
    return_7d=_float(htf.get('return_7d_pct'), None) if isinstance(htf,dict) else 0.0
    if return_7d is None: return_7d=0.0
    drift_h=candidate_usd*max(0.0, -(return_7d/100.0))/(7*24)
    margin, posture_regime=entry_opportunity_margin(policy, now)
    expected_net_per_hour=best['expected_fee_h']-drift_h
    expected_net=expected_net_per_hour*horizon
    required=0.88*margin
    if expected_net < required: return None
    min_lifetime_edge=_float(policy.get('entry_opportunity_min_lifetime_edge_usd'), ENTRY_OPPORTUNITY_DEFAULTS['entry_opportunity_min_lifetime_edge_usd'])
    lifetime_hours=_float(policy.get('entry_opportunity_lifetime_hours'), ENTRY_OPPORTUNITY_DEFAULTS['entry_opportunity_lifetime_hours'])
    expected_lifetime_edge_usd=expected_net_per_hour*lifetime_hours
    floor_usd=min(candidate_usd, min_usd)
    floor_pos_per_bin=floor_usd/best['width_bins']
    floor_expected_fee_h=best['fee_velocity_usd_per_hour']*floor_pos_per_bin/(best['active_bin_depth_usd']+floor_pos_per_bin)
    floor_drift_h=floor_usd*max(0.0, -(return_7d/100.0))/(7*24)
    floor_expected_net_per_hour=floor_expected_fee_h-floor_drift_h
    floor_lifetime_edge_usd=floor_expected_net_per_hour*lifetime_hours
    if min_lifetime_edge > 0 and lifetime_hours > 0 and floor_lifetime_edge_usd < min_lifetime_edge: return None
    return {'code':'entry_opportunity','severity':'medium','pool':best['pool'],'candidate_usd':round(candidate_usd,2),'idle_usd':round(idle_usd,2),'expected_fee_h':round(best['expected_fee_h'],6),'drift_h':round(drift_h,6),'margin':round(margin,6),'horizon_hours':round(horizon,6),'expected_net_usd':round(expected_net,6),'required_net_usd':round(required,6),'expected_lifetime_edge_usd':round(expected_lifetime_edge_usd,6),'floor_usd':round(floor_usd,2),'floor_expected_lifetime_edge_usd':round(floor_lifetime_edge_usd,6),'min_lifetime_edge_usd':round(min_lifetime_edge,6),'lifetime_hours':round(lifetime_hours,6),'reference_range_pct':round(ref_pct,6),'width_bins':best['width_bins'],'pos_per_bin':round(best['pos_per_bin'],6),'active_bin_depth_usd':round(best['active_bin_depth_usd'],2),'fee_velocity_usd_per_hour':round(best['fee_velocity_usd_per_hour'],6),'posture_regime':posture_regime}

def track_entry_opportunity(reason, now_ms_, state):
    state=dict(state) if isinstance(state,dict) else {}; changed=False
    since=_int_or_none(state.get('entry_opportunity_since_ms'))
    if reason:
        if since is None:
            state['entry_opportunity_since_ms']=now_ms_; changed=True
            return [], state
        if now_ms_ > since:
            out=dict(reason); out['entry_opportunity_since_ms']=since
            return [out], None
        return [], None
    if since is not None:
        state.pop('entry_opportunity_since_ms', None); changed=True
    return [], state if changed else None

def _fee_velocity_change_threshold_pct(policy):
    return (policy.get('fee_velocity_growth_ratio',1.5)-1)*100

def _fee_velocity_change_ok(fg, policy):
    return abs(fg.get('fee_velocity_change_pct') or 0) >= _fee_velocity_change_threshold_pct(policy)

def _fee_velocity_change_reason(fg, policy, **extra):
    _tf=magnitude_severity(fg.get('fee_velocity_change_pct') or 0, _fee_velocity_change_threshold_pct(policy))
    reason={'code':'fee_velocity_change','fee_velocity_change_pct':fg.get('fee_velocity_change_pct'),'severity':_tf,'magnitude_tier':_tf}
    reason.update(extra)
    return reason

def _fee_velocity_spike_baseline(level, change_pct):
    if level is None or change_pct <= -100: return None
    return level/(1+change_pct/100)

def _fee_velocity_sustained_ticks(policy):
    v=policy.get('fee_velocity_sustained_ticks')
    return 1 if v is None else int(v)

def _trend_return(trends, metric):
    horizon='6h' if metric == 'ret_6h_pct' else '24h'
    h=((trends.get('horizons') or {}).get(horizon) or {}).get('price_return_pct')
    if _number(h): return float(h)
    v=(trends.get('trend_regime_now') or {}).get(metric)
    return float(v) if _number(v) else None

def _inventory_metric(packet, trends, metric):
    if metric == 'hype_price_usd':
        v=(packet.get('derived') or {}).get('hype_price_usd')
        return float(v) if _number(v) else None
    if metric in ('ret_6h_pct','ret_24h_pct'): return _trend_return(trends, metric)
    return None

def _inventory_invalidation_met(record, packet, trends):
    inv=record.get('invalidation')
    if not isinstance(inv, dict): return False
    left=_inventory_metric(packet, trends, inv.get('metric'))
    if left is None or not _number(inv.get('value')): return False
    right=float(inv.get('value')); op=inv.get('op')
    return {'>':left>right,'>=':left>=right,'<':left<right,'<=':left<=right}.get(op, False)

def inventory_posture_record_status(packet, now):
    record=load_json(Path('state/inventory_posture.json'), None)
    if not isinstance(record, dict): return 'missing'
    try: review_at=int(record.get('review_at_ms'))
    except Exception: return 'missing'
    if review_at < now: return 'expired'
    trends=load_json(Path('research/market_trends.json'), {})
    return 'falsified' if _inventory_invalidation_met(record, packet, trends if isinstance(trends, dict) else {}) else 'valid'

def _inventory_alpha(packet, policy, external_state=True):
    inv=(packet.get('derived') or {}).get('inventory') or {}
    hype_share=inv.get('hype_share_pct'); gap_pct=inv.get('inventory_gap_pct')
    ret_24h_pct=None
    if external_state:
        trends=load_json(Path('research/market_trends.json'), {})
        if isinstance(trends, dict): ret_24h_pct=_trend_return(trends, 'ret_24h_pct')
    positions=(packet.get('derived') or {}).get('positions') or []
    fee_vel=sum(float(p.get('position_fee_velocity_usd_per_hour') or 0) for p in positions)
    fee_offset_24h_usd=round(fee_vel*24, 2)
    usdc=float(inv.get('usdc_exposure_usd') or 0)
    equity=float(inv.get('hype_exposure_usd') or 0)+usdc
    gap_usd=(equity*float(gap_pct)/100.0) if gap_pct is not None and equity>0 else None
    exposure=max(usdc, gap_usd or 0.0)
    drag=None
    if ret_24h_pct is not None and exposure>0:
        drag=round(exposure*max(float(ret_24h_pct), 0)/100.0, 2)
    return {'hype_share_pct':hype_share,'inventory_gap_pct':gap_pct,'ret_24h_pct':ret_24h_pct,'underweight_alpha_drag_if_24h_return_repeats_usd':drag,'fee_offset_24h_usd':fee_offset_24h_usd}

def track_fee_velocity_spike(fg, policy, now_ms_, state):
    state=dict(state) if isinstance(state,dict) else {}; changed=False
    ratio=policy.get('fee_velocity_growth_ratio',1.5); level=fg.get('fee_velocity_usd_per_hour'); change_pct=fg.get('fee_velocity_change_pct') or 0
    since=_int_or_none(state.get('fee_velocity_spike_since_ms')); baseline=state.get('fee_velocity_spike_baseline')
    if since is not None:
        threshold=(ratio*baseline) if baseline is not None else None
        if level is not None and threshold is not None and level >= threshold:
            return [_fee_velocity_change_reason(fg, policy, spike_baseline=baseline, sustained=True)], None
        state.pop('fee_velocity_spike_since_ms', None); state.pop('fee_velocity_spike_baseline', None); changed=True
        return [], state if changed else None
    if _fee_velocity_change_ok(fg, policy):
        bl=_fee_velocity_spike_baseline(level, change_pct)
        if bl is not None:
            state['fee_velocity_spike_since_ms']=now_ms_; state['fee_velocity_spike_baseline']=bl; changed=True
    return [], state if changed else None

def persist_wake_condition_state(state):
    if state is not None: write_json(Path('state/wake_condition_state.json'), state)

def raw_reasons(packet, policy, limits, now=None, external_state=True):
    reasons=[]; enabled=set(policy.get('enabled_conditions',[])); d=packet.get('derived') or {}
    blocking_pair_errors=core_pair_errors(d)
    if external_state and (ROOT/limits.get('emergency_stop_path','state/emergency_stop')).exists() and 'emergency_stop' in enabled: reasons.append({'code':'emergency_stop','severity':'critical','cooldown_exempt':True})
    stale=[name for name,src in (packet.get('sources') or {}).items() if not src.get('ok') or src.get('age_seconds',0)>limits.get('max_data_age_seconds',180)]
    if stale and policy.get('stale_data_wakes') and 'stale_or_disagreeing_data' in enabled: reasons.append({'code':'stale_or_disagreeing_data','sources':stale,'severity':'high'})
    if blocking_pair_errors and 'stale_or_disagreeing_data' in enabled: reasons.append({'code':'wrong_pair_configured','pools':[x.get('pool') for x in blocking_pair_errors],'severity':'critical','cooldown_exempt':True})
    dis=d.get('price_source_disagreement_bps')
    if dis is not None and dis>limits.get('max_source_price_disagreement_bps',75) and policy.get('source_disagreement_wakes') and 'stale_or_disagreeing_data' in enabled: reasons.append({'code':'source_disagreement','bps':dis,'severity':'high','magnitude_tier':magnitude_severity(dis, limits.get('max_source_price_disagreement_bps',75))})
    active_pending_count = None
    if external_state:
        pending,pending_error=load_json_checked(Path('state/pending_transactions.json'), [], expected_type=list, empty_is_error=True, missing_is_error=True)
        if pending_error: reasons.append({'code':'malformed_pending_transactions','severity':'critical','cooldown_exempt':True})
        new_pending=[p for p in pending if isinstance(p,dict) and p.get('status') in ACTIVE_PENDING_STATUSES]
        active_pending_count=len([p for p in new_pending if not p.get('manual_review_required')])
        # manual_review_required pendings still raise the pending_transaction wake
        # (awareness) but no longer suppress scheduled reviews or entries: a stuck
        # record awaiting a human must not freeze autonomy.
        if new_pending and policy.get('pending_tx_wakes') and 'pending_transaction' in enabled: reasons.append({'code':'pending_transaction','operations':[{'id':p.get('idempotency_key'),'status':p.get('status'),'step':p.get('step')} for p in new_pending[:5]],'count':len(new_pending),'severity':'high'})
    sources_ok=all(src.get('ok') for src in (packet.get('sources') or {}).values()) and not stale
    dis_ok=dis is None or dis <= limits.get('max_source_price_disagreement_bps',75)
    pending_ok=active_pending_count in (None,0)
    if 'flat_entry_review' in enabled and policy.get('flat_entry_review_wakes', True) and not (d.get('positions') or []):
        if sources_ok and dis_ok and not blocking_pair_errors and pending_ok:
            reasons.append({'code':'flat_entry_review','severity':'low','position_count':0,'interval_seconds':int(policy.get('flat_entry_review_interval_seconds',3600) or 3600)})
    if 'active_portfolio_review' in enabled and policy.get('active_portfolio_review_wakes', True) and (d.get('positions') or []):
        if sources_ok and dis_ok and not blocking_pair_errors and pending_ok:
            reasons.append({'code':'active_portfolio_review','severity':'low','position_count':len(d.get('positions') or []),'interval_seconds':int(policy.get('active_portfolio_review_interval_seconds',7200) or 7200)})
    inv=d.get('inventory') or {}
    if 'inventory_below_band' in enabled:
        min_share=float(policy.get('inventory_min_hype_share_pct',70) or 70); min_equity=float(policy.get('inventory_min_equity_usd',200) or 200)
        hype_share=inv.get('hype_share_pct'); equity=float(inv.get('hype_exposure_usd') or 0)+float(inv.get('usdc_exposure_usd') or 0)
        if hype_share is not None and equity >= min_equity and float(hype_share) < min_share and sources_ok and dis_ok and not blocking_pair_errors and pending_ok:
            status=inventory_posture_record_status(packet, now)
            if status != 'valid':
                alpha=_inventory_alpha(packet, policy, external_state=external_state)
                reasons.append({'code':'inventory_below_band','severity':'medium','hype_share_pct':float(hype_share),'inventory_gap_pct':inv.get('inventory_gap_pct'),'record_status':status,'interval_seconds':int(policy.get('inventory_review_interval_seconds',21600) or 21600),**alpha})
    total_claimable=sum(float(p.get('claimable_fee_usd') or 0) for p in d.get('positions') or [])
    if 'claim_fees_due' in enabled and (d.get('positions') or []):
        min_claimable=float(policy.get('claim_min_claimable_usd',3.0) or 3.0)
        if total_claimable >= min_claimable and sources_ok and dis_ok and not blocking_pair_errors and pending_ok:
            reasons.append({'code':'claim_fees_due','severity':'low','claimable_usd':round(total_claimable,2),'interval_seconds':int(policy.get('claim_review_interval_seconds',21600) or 21600)})
    if 'strategy_recommendation' in enabled and policy.get('strategy_recommendation_wakes', True):
        active_recs=[]
        for rec in read_jsonl(Path('research/trade_recommendations.jsonl')):
            if rec.get('status')!='active' or rec.get('recommended_action')!='consider_enter': continue
            exp=rec.get('expires_at_ms')
            if isinstance(exp,int) and exp < now: continue
            if rec.get('pair') not in (None,PAIR): continue
            max_usd=rec.get('max_usd')
            if isinstance(max_usd,(int,float)) and max_usd>limits.get('max_usd_per_position',250): continue
            active_recs.append({'id':rec.get('id'),'strategy_id':rec.get('strategy_id'),'pool':rec.get('pool'),'confidence':rec.get('confidence'),'max_usd':rec.get('max_usd')})
        if active_recs and sources_ok and dis_ok and not blocking_pair_errors and pending_ok:
            reasons.append({'code':'strategy_recommendation','severity':'medium','recommendations':active_recs[:5],'count':len(active_recs)})
    m=d.get('market') or {}; rets=m.get('price_returns_bps') or {}
    if 'material_price_move' in enabled and (abs(rets.get('5m') or 0)>=policy.get('material_price_move_bps_5m',60) or abs(rets.get('15m') or 0)>=policy.get('material_price_move_bps_15m',120)):
        _t5=magnitude_severity(rets.get('5m') or 0, policy.get('material_price_move_bps_5m',60)); _t15=magnitude_severity(rets.get('15m') or 0, policy.get('material_price_move_bps_15m',120))
        _tier='high' if 'high' in (_t5,_t15) else 'medium'
        reasons.append({'code':'material_price_move','returns_bps':rets,'severity':_tier,'magnitude_tier':_tier})
    if 'volume_growth' in enabled and (m.get('volume_growth_ratio') or 0)>=policy.get('volume_growth_ratio',1.8) and (m.get('volume_usd_5m') or 0)>=policy.get('volume_min_usd_5m',100000):
        _tv=magnitude_severity(m.get('volume_growth_ratio') or 0, policy.get('volume_growth_ratio',1.8))
        reasons.append({'code':'volume_growth','ratio':m.get('volume_growth_ratio'),'volume_usd_5m':m.get('volume_usd_5m'),'severity':_tv,'magnitude_tier':_tv})
    fg=d.get('fee_generation') or {}
    if 'fee_velocity_change' in enabled and _fee_velocity_change_ok(fg, policy) and _fee_velocity_sustained_ticks(policy) <= 1:
        reasons.append(_fee_velocity_change_reason(fg, policy))
    range_risk_enabled='position_range_risk' in enabled or 'position_liquidity_inactive' in enabled
    for pos in d.get('positions') or []:
        if pos.get('out_of_range') and range_risk_enabled: reasons.append({'code':'out_of_range','pool':pos.get('pool'),'position':pos.get('position'),'activeBinId':pos.get('activeBinId'),'lowerBinId':pos.get('lowerBinId'),'upperBinId':pos.get('upperBinId'),'severity':'high','cooldown_exempt':bool(pos.get('newly_out_of_range'))})
        elif pos.get('inactive_at_active_bin') and range_risk_enabled: reasons.append({'code':'position_liquidity_inactive','pool':pos.get('pool'),'position':pos.get('position'),'activeBinId':pos.get('activeBinId'),'lowerBinId':pos.get('lowerBinId'),'upperBinId':pos.get('upperBinId'),'nonzeroLiquidityLowerBinId':pos.get('nonzeroLiquidityLowerBinId'),'nonzeroLiquidityUpperBinId':pos.get('nonzeroLiquidityUpperBinId'),'inactive_direction':pos.get('inactive_direction'),'severity':'high','cooldown_exempt':bool(pos.get('newly_inactive_at_active_bin'))})
        elif pos.get('in_range') and range_risk_enabled and ((pos.get('edge_distance_bps') is not None and pos.get('edge_distance_bps')<=policy['position_near_edge_bps']) if isinstance(policy.get('position_near_edge_bps'),(int,float)) else (pos.get('edge_pct') is not None and pos.get('edge_pct')<=policy.get('position_near_edge_pct',20))): reasons.append({'code':'position_near_edge','pool':pos.get('pool'),'position':pos.get('position'),'edge_pct':pos.get('edge_pct'),'edge_distance_bps':pos.get('edge_distance_bps'),'severity':'high'})
    if packet.get('policy_error') and 'stale_or_disagreeing_data' in enabled: reasons.append({'code':'wake_policy_invalid','severity':'high','detail':packet.get('policy_error')[:180]})
    if d.get('closed_positions') and policy.get('closed_trade_review_wakes') and 'post_close_review_due' in enabled: reasons.append({'code':'post_close_review_due','positions':[p.get('position') for p in d.get('closed_positions')],'severity':'high','cooldown_exempt':True})
    return reasons

def fingerprint(reason):
    stable={'code':reason.get('code')}
    if reason.get('magnitude_tier') is not None: stable['magnitude_tier']=reason.get('magnitude_tier')
    for key in ('pool','position','sources'):
        if reason.get(key) is not None: stable[key]=reason.get(key)
    if reason.get('operations') is not None:
        stable['operations']=[{'id':x.get('id'),'status':x.get('status'),'step':x.get('step')} for x in reason.get('operations')]
    if reason.get('positions') is not None: stable['positions']=reason.get('positions')
    if reason.get('recommendations') is not None: stable['recommendations']=[x.get('id') for x in reason.get('recommendations')]
    return hashlib.sha256(json.dumps(stable,sort_keys=True).encode()).hexdigest()[:16]

def _cooldown_entry(value, persistent=False):
    if isinstance(value,dict):
        try: last=int(value.get('last_ms') or 0)
        except Exception: last=0
        try: streak=int(value.get('streak', 0 if persistent else -1))
        except Exception: streak=0 if persistent else -1
        return {'last_ms':last,'streak':streak}
    try: last=int(value or 0)
    except Exception: last=0
    return {'last_ms':last,'streak':0 if persistent else -1}

def apply_cooldown(reasons, policy, now_ms_, state):
    state=state if isinstance(state,dict) else {}; default_cool=int(policy.get('cooldown_seconds') or 0)*1000; max_mult=int(policy.get('persistent_cooldown_max_multiplier',8) or 8); kept=[]; suppressed=[]
    seen={fingerprint(r):r.get('code') for r in reasons}; new_state={}
    for fp,v in state.items():
        entry=_cooldown_entry(v, seen.get(fp) in PERSISTENT_CODES)
        if fp not in seen and entry['streak']>=0: continue
        if fp in seen or now_ms_-entry['last_ms']<=COOLDOWN_STATE_TTL_MS: new_state[fp]=entry
    for r in reasons:
        cool=default_cool; persistent=r.get('code') in PERSISTENT_CODES
        if r.get('code')=='flat_entry_review': cool=int(policy.get('flat_entry_review_interval_seconds') or 3600)*1000
        elif r.get('code')=='active_portfolio_review': cool=int(policy.get('active_portfolio_review_interval_seconds') or 7200)*1000
        elif r.get('code')=='inventory_below_band': cool=int(policy.get('inventory_review_interval_seconds') or 21600)*1000
        elif r.get('code')=='claim_fees_due': cool=int(policy.get('claim_review_interval_seconds') or 21600)*1000
        fp=fingerprint(r); fresh=fp not in state; entry=_cooldown_entry(state.get(fp), persistent); last=entry['last_ms']; exempt=r.get('cooldown_exempt') or r.get('severity')=='critical'
        if persistent: cool*=min(2**max(entry['streak'],0), max_mult)
        if exempt or cool==0 or fresh or now_ms_-last>=cool:
            kept.append(r)
            streak=(entry['streak'] if exempt else entry['streak']+1) if not fresh else 0
            new_state[fp]={'last_ms':now_ms_,'streak':streak if persistent else -1}
        else: suppressed.append({'code':r.get('code'),'fingerprint':fp,'last_ms':last})
    return kept, suppressed, new_state

def persist_cooldown_state(state):
    if state is not None: write_json(Path('state/wake_cooldowns.json'), state)

def evaluate(packet, policy, limits, apply_cd=True, external_state=True):
    now=now_ms(); registry_state=None; wake_condition_state=None; reasons=raw_reasons(packet, policy, limits, now, external_state=external_state); suppressed=[]; suppressed_healthy=[]; cooldown_state=None
    enabled=set(policy.get('enabled_conditions') or []); tick_ms=now if external_state else int(packet.get('ts_ms') or now)
    needs_wake_state='entry_opportunity' in enabled or ('fee_velocity_change' in enabled and _fee_velocity_sustained_ticks(policy)>1)
    if needs_wake_state:
        state=load_json(Path('state/wake_condition_state.json'), {}) if external_state else policy.get('_transient_wake_condition_state', {})
        if 'fee_velocity_change' in enabled and _fee_velocity_sustained_ticks(policy)>1:
            fg=(packet.get('derived') or {}).get('fee_generation') or {}
            fv_reasons, st=track_fee_velocity_spike(fg, policy, tick_ms, state)
            reasons.extend(fv_reasons)
            if st is not None: state=st; wake_condition_state=st
            elif fv_reasons:
                state.pop('fee_velocity_spike_since_ms', None); state.pop('fee_velocity_spike_baseline', None)
                wake_condition_state=state
        if 'entry_opportunity' in enabled:
            entry_reason=entry_opportunity_reason(packet, policy, limits, now) if scheduled_review_guard(packet, limits, external_state=external_state) else None
            entry_reasons, st=track_entry_opportunity(entry_reason, tick_ms, state)
            reasons.extend(entry_reasons)
            if st is not None: wake_condition_state=st
            elif entry_reasons:
                state.pop('entry_opportunity_since_ms', None); wake_condition_state=state
        if not external_state and wake_condition_state is not None: policy['_transient_wake_condition_state']=wake_condition_state
    if external_state and 'invalidation_breach' in set(policy.get('enabled_conditions') or []):
        breach_reasons, registry_state=track_invalidation_breaches((packet.get('derived') or {}).get('positions') or [], now, limits)
        reasons.extend(breach_reasons)
    prior_cooldown_state=None
    if apply_cd:
        prior_cooldown_state=load_json(Path('state/wake_cooldowns.json'), {})
        if not isinstance(prior_cooldown_state,dict): prior_cooldown_state={}
        reasons, suppressed, cooldown_state=apply_cooldown(reasons, policy, now, prior_cooldown_state)
    if apply_cd and external_state and reasons:
        try: coalesce_ms=int(policy.get('healthy_book_coalesce_seconds') or 0)*1000
        except Exception: coalesce_ms=0
        if coalesce_ms>0:
            state=wake_condition_state if isinstance(wake_condition_state,dict) else load_json(Path('state/wake_condition_state.json'), {})
            last_wake=_int_or_none((state or {}).get('last_agent_wake_ms'))
            d=packet.get('derived') or {}; opportunistic={'fee_velocity_change','volume_growth','material_price_move','claim_fees_due'}
            pending,pending_error=load_json_checked(Path('state/pending_transactions.json'), [], expected_type=list, empty_is_error=True, missing_is_error=True)
            active_pending=[] if pending_error else [p for p in pending if isinstance(p,dict) and p.get('status') in ACTIVE_PENDING_STATUSES and not p.get('manual_review_required')]
            positions=d.get('positions') or []
            healthy=not core_pair_errors(d) and not pending_error and not active_pending and all(p.get('active_liquidity_in_range') is True and not p.get('economically_out_of_range') and not p.get('newly_out_of_range') and not p.get('newly_inactive_at_active_bin') for p in positions)
            if last_wake is not None and now-last_wake<coalesce_ms and all(r.get('code') in opportunistic for r in reasons) and healthy:
                suppressed_healthy=[{'code':r.get('code'),'fingerprint':fingerprint(r),'last_ms':last_wake} for r in reasons]
                reasons=[]
                cooldown_state=prior_cooldown_state
                wake_condition_state=state
    if external_state and reasons:
        state=wake_condition_state if isinstance(wake_condition_state,dict) else load_json(Path('state/wake_condition_state.json'), {})
        state=dict(state) if isinstance(state,dict) else {}
        state['last_agent_wake_ms']=now
        wake_condition_state=state
    d=packet.get('derived') or {}; m=d.get('market') or {}; perp=m.get('perp') or {}; oi_hist=(d.get('short_history') or {}).get('open_interest') or []
    oi_change_pct=pct_change(oi_hist[-1], oi_hist[-2]) if len(oi_hist) >= 2 else None
    t=load_json(Path('research/market_trends.json'), {}) if external_state else {}; regime={'trend':(t.get('trend_regime_now') or {}).get('regime'),'vol':(t.get('volatility_regime_now') or {}).get('regime')} if external_state else None
    wake={'wakeAgent':bool(reasons),'reasons':reasons,'suppressed_by_cooldown':suppressed,'suppressed_by_healthy_book':suppressed_healthy,'evaluated_at_ms':now,'packet_ts_ms':packet.get('ts_ms'),'policy_error':packet.get('policy_error'),'compact_context':{'base_price_usd':d.get('base_price_usd'),'hype_price_usd':d.get('hype_price_usd'),'pair':d.get('pair'),'returns_bps':m.get('price_returns_bps'),'volume_growth_ratio':m.get('volume_growth_ratio'),'rsi':(m.get('rsi') or {}).get('current'),'macd_histogram_delta':(m.get('macd') or {}).get('histogram_delta'),'source_disagreement_bps':d.get('price_source_disagreement_bps'),'fee_generation':d.get('fee_generation'),'regime':regime,'inventory':d.get('inventory'),'inventory_alpha':_inventory_alpha(packet, policy, external_state=external_state),'perp':{'funding_rate':perp.get('funding_rate'),'basis_bps':perp.get('basis_bps'),'oi_change_pct':oi_change_pct},'positions':[{'position':p.get('position'),'pool':p.get('pool'),'out_of_range':p.get('out_of_range'),'inactive_at_active_bin':p.get('inactive_at_active_bin'),'active_liquidity_in_range':p.get('active_liquidity_in_range'),'edge_pct':p.get('edge_pct'),'activeLiquidityEdgePct':p.get('activeLiquidityEdgePct'),'value_usd':p.get('value_usd'),'claimable_fee_usd':p.get('claimable_fee_usd')} for p in (d.get('positions') or [])[:3]]}}
    if cooldown_state is not None: wake['_cooldown_state']=cooldown_state
    if registry_state is not None: wake['_invalidation_registry_state']=registry_state
    if wake_condition_state is not None and external_state: wake['_wake_condition_state']=wake_condition_state
    return wake

def collect_once():
    load_env_file_allowlist()
    limits=load_json(Path('config/trading_limits.json'), {}); policy, perr=load_policy(); prev=load_json(Path('state/latest_market_packet.json'), {})
    authoritative=load_json(Path('state/open_positions.json'), None)
    noncore_pools, watchlist_note=noncore_pool_plan(authoritative if isinstance(authoritative,list) else [], limits)
    sources={'market_data':source_result('market_data',collect_binance),'jupiter':source_result('jupiter',collect_jupiter),'pool_market':source_result('pool_market',collect_pool_market),'rpc_wallet_public':source_result('rpc_wallet_public',collect_rpc_wallet),'meteora':source_result('meteora',lambda: collect_meteora(noncore_pools))}
    if not isinstance(authoritative,list):
        sources['meteora']={'ok':False,'name':'meteora','ts_ms':now_ms(),'error':'malformed_authoritative_open_positions','age_seconds':0}
        authoritative=[]
    packet={'schema_version':1,'ts_ms':now_ms(),'universe':UNIVERSE,'sources':sources,'derived':derive_packet(sources, authoritative),'policy_error':perr}; add_histories(packet, prev)
    if watchlist_note and watchlist_note.get('status') != 'fresh':
        packet['derived']['non_core_pool_watchlist']=watchlist_note
    blocking_pair_errors=core_pair_errors(packet['derived'])
    if sources['meteora'].get('ok') and sources['rpc_wallet_public'].get('ok') and not blocking_pair_errors:
        write_json(Path('state/open_positions.json'), packet['derived'].get('positions') or []); write_json(Path('state/position_sync_status.json'), {'status':'synced','ts_ms':packet['ts_ms'],'count':len(packet['derived'].get('positions') or [])})
    else:
        write_json(Path('state/position_sync_status.json'), {'status':'unknown_block_exposure_increase','ts_ms':packet['ts_ms'],'reason':sources['meteora'].get('error') or sources['rpc_wallet_public'].get('error') or blocking_pair_errors or packet['derived'].get('pair_errors')})
    wake=evaluate(packet, policy, limits); cooldown_state=wake.pop('_cooldown_state', None); invalidation_registry_state=wake.pop('_invalidation_registry_state', None); wake_condition_state=wake.pop('_wake_condition_state', None); write_json(Path('state/latest_market_packet.json'), packet); write_json(Path('state/latest_wake_evaluation.json'), wake); append_jsonl(Path('history/market_snapshots.jsonl'), {'packet':packet,'wake':wake}); persist_cooldown_state(cooldown_state); persist_invalidation_registry(invalidation_registry_state); persist_wake_condition_state(wake_condition_state); mark_close_events_seen(packet['derived'].get('close_event_ids') or []); return packet,wake

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--once',action='store_true'); ap.add_argument('--print-summary',action='store_true'); args=ap.parse_args(); packet,wake=collect_once()
    if args.print_summary: print(json.dumps({'ok':True,'wakeAgent':wake['wakeAgent'],'reasons':wake['reasons'],'suppressed_by_cooldown':wake.get('suppressed_by_cooldown'),'compact_context':wake['compact_context'],'source_ok':{k:v.get('ok') for k,v in packet['sources'].items()},'position_count':len(packet['derived'].get('positions') or [])}, indent=2))
if __name__=='__main__': main()
