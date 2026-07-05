
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from scripts.market_features import rsi, macd, summarize_ohlcv, volatility
from scripts import market_watch as mw


class MarketFeatureTests(unittest.TestCase):
    def test_rsi_bounds_and_slope_input(self):
        vals=[1,2,3,2,3,4,5,6,5,6,7,8,7,8,9,10,11,10,11,12]
        out=rsi(vals,14)
        self.assertTrue(out)
        self.assertTrue(all(0 <= x <= 100 for x in out))
    def test_macd_histogram(self):
        vals=[float(i)+((i%3)-1)*0.1 for i in range(1,60)]
        m=macd(vals)
        self.assertEqual(len(m['macd']), len(m['signal']))
        self.assertEqual(len(m['signal']), len(m['histogram']))
    def test_summarize_ohlcv(self):
        kl=[]
        for i in range(40): kl.append([0,0,0,0,str(100+i*0.2),0,0,str(1000+i*10)])
        s=summarize_ohlcv(kl)
        self.assertIn('price_returns_bps', s)
        self.assertIn('rsi', s)
        self.assertIn('macd', s)
        self.assertIsNotNone(s['volume_growth_ratio'])

    def test_summarize_daily_htf_math(self):
        closes=[100.0]*110 + [120.0]*59 + [100.0]*30 + [105.0]
        htf=mw.summarize_daily_htf(closes, 1234)

        self.assertEqual(htf['coverage_days'], 200)
        self.assertAlmostEqual(htf['return_7d_pct'], 5.0)
        self.assertAlmostEqual(htf['return_30d_pct'], 5.0)
        self.assertAlmostEqual(htf['return_90d_pct'], 5.0)
        self.assertAlmostEqual(htf['price_vs_ma50_pct'], (105.0/107.7-1)*100)
        self.assertAlmostEqual(htf['ma50_slope_20d_pct'], (107.7/115.6-1)*100)
        self.assertAlmostEqual(htf['price_vs_ma200_pct'], (105.0/105.925-1)*100)
        self.assertAlmostEqual(htf['drawdown_from_90d_high_pct'], -12.5)
        self.assertAlmostEqual(htf['realized_vol_30d_pct'], math.sqrt(870/1080))
        self.assertEqual(htf['source'], 'binance_usdm_futures')
        self.assertEqual(htf['fetched_at_ms'], 1234)

    def test_summarize_daily_htf_insufficient_coverage(self):
        htf=mw.summarize_daily_htf([100.0]*7, 1234)

        self.assertEqual(htf['coverage_days'], 7)
        self.assertIsNone(htf['return_7d_pct'])
        self.assertIsNone(htf['return_30d_pct'])
        self.assertIsNone(htf['return_90d_pct'])
        self.assertIsNone(htf['price_vs_ma50_pct'])
        self.assertIsNone(htf['ma50_slope_20d_pct'])
        self.assertIsNone(htf['price_vs_ma200_pct'])
        self.assertIsNone(htf['drawdown_from_90d_high_pct'])
        self.assertIsNone(htf['realized_vol_30d_pct'])

    def test_cached_daily_htf_reuses_fresh_cache(self):
        old=mw.ROOT
        with tempfile.TemporaryDirectory() as td:
            mw.ROOT=Path(td); (mw.ROOT/'state').mkdir()
            cached={'source':'binance_usdm_futures','fetched_at_ms':1000,'coverage_days':200}
            (mw.ROOT/'state/htf_cache.json').write_text(json.dumps({'fetched_at_ms':1000,'htf':cached}))
            with mock.patch.object(mw, 'now_ms', return_value=2000), mock.patch.object(mw, 'fetch_daily_htf', side_effect=AssertionError('should not refetch')):
                htf=mw.cached_daily_htf('endpoint', 'HYPEUSDT', 'binance_usdm_futures')
        mw.ROOT=old

        self.assertEqual(htf, cached)

    def test_cached_daily_htf_serves_stale_cache_on_failure(self):
        old=mw.ROOT
        with tempfile.TemporaryDirectory() as td:
            mw.ROOT=Path(td); (mw.ROOT/'state').mkdir()
            cached={'source':'binance_usdm_futures','fetched_at_ms':1000,'coverage_days':200}
            (mw.ROOT/'state/htf_cache.json').write_text(json.dumps({'fetched_at_ms':1000,'htf':cached}))
            with mock.patch.object(mw, 'now_ms', return_value=1000+mw.HTF_STALE_MS+1), mock.patch.object(mw, 'fetch_daily_htf', side_effect=RuntimeError('binance down')):
                htf=mw.cached_daily_htf('endpoint', 'HYPEUSDT', 'binance_usdm_futures')
        mw.ROOT=old

        self.assertEqual(htf['coverage_days'], 200)
        self.assertTrue(htf['stale'])

    def test_cached_daily_htf_failure_without_cache_is_none(self):
        old=mw.ROOT
        with tempfile.TemporaryDirectory() as td:
            mw.ROOT=Path(td)
            with mock.patch.object(mw, 'now_ms', return_value=2000), mock.patch.object(mw, 'fetch_daily_htf', side_effect=RuntimeError('binance down')):
                htf=mw.cached_daily_htf('endpoint', 'HYPEUSDT', 'binance_usdm_futures')
        mw.ROOT=old

        self.assertIsNone(htf)

    def test_enrich_meteora_adds_active_bin_depth_usd(self):
        pool = {
            'pool': 'POOL_A',
            'tokenX': {'mint': mw.BASE, 'decimals': 9},
            'tokenY': {'mint': mw.QUOTE, 'decimals': 6},
            'activeBin': {'binId': 1, 'xAmount': '2000000000', 'yAmount': '3000000'},
            'reserves': {'xAmount': {'raw': '1000000000'}, 'yAmount': {'raw': '1000000'}},
            'feeInfo': {'baseFeeRatePercentage': '0.2', 'protocolFeePercentage': '0'},
            'positions': [],
        }

        pools, _, _, _, _ = mw.enrich_meteora({'meteora': {'data': [pool]}}, 10, [], True)

        self.assertEqual(pools[0]['active_bin_depth_usd'], 23.0)

    def test_enrich_meteora_missing_active_bin_depth_is_none(self):
        pool = {
            'pool': 'POOL_A',
            'tokenX': {'mint': mw.BASE, 'decimals': 9},
            'tokenY': {'mint': mw.QUOTE, 'decimals': 6},
            'reserves': {'xAmount': {'raw': '1000000000'}, 'yAmount': {'raw': '1000000'}},
            'feeInfo': {'baseFeeRatePercentage': '0.2', 'protocolFeePercentage': '0'},
            'positions': [],
        }

        pools, _, _, _, _ = mw.enrich_meteora({'meteora': {'data': [pool]}}, 10, [], True)

        self.assertIsNone(pools[0]['active_bin_depth_usd'])

    def test_collect_binance_perp_fields(self):
        calls=[]
        def fake_http(url, **_kwargs):
            calls.append(url)
            if 'premiumIndex' in url:
                return {'lastFundingRate':'0.00005','markPrice':'100.5','indexPrice':'100.0','nextFundingTime':1700000000000}
            if 'openInterest' in url:
                return {'openInterest':'5240000'}
            kl=[]
            for i in range(96):
                close=60+i*0.05
                kl.append([0, str(close), str(close+0.1), str(close-0.1), str(close), "10", 0, str(1000+i), 1, "5", "500", "0"])
            return kl
        old=mw.ROOT
        with tempfile.TemporaryDirectory() as td:
            mw.ROOT=Path(td); (mw.ROOT/'config').mkdir()
            (mw.ROOT/'config/trading_limits.json').write_text(json.dumps({'market_data':{'binance_symbol':'HYPEUSDT','binance_market':'futures_usdm'}}))
            with mock.patch.object(mw, 'http_json', side_effect=fake_http), mock.patch.object(mw, 'cached_daily_htf', return_value=None):
                data=mw.collect_binance()
        mw.ROOT=old
        self.assertTrue(any('premiumIndex' in u for u in calls))
        self.assertTrue(any('openInterest' in u for u in calls))
        self.assertEqual(data['_perp']['lastFundingRate'], '0.00005')
        self.assertEqual(data['_perp']['openInterest'], '5240000')

    def test_derive_packet_perp_basis_and_histories(self):
        sources={'market_data':{'ok':True,'data':{'price':100.0,'_perp':{'lastFundingRate':'0.0001','nextFundingTime':1700000000000,'markPrice':'101.0','indexPrice':'100.0','openInterest':'5000000'}}},'jupiter':{'ok':False},'meteora':{'ok':False},'pool_market':{'ok':False},'rpc_wallet_public':{'ok':False}}
        derived=mw.derive_packet(sources, [])
        perp=derived['market']['perp']
        self.assertEqual(perp['funding_rate'], 0.0001)
        self.assertEqual(perp['next_funding_ms'], 1700000000000)
        self.assertEqual(perp['basis_bps'], 100.0)
        self.assertEqual(perp['open_interest'], 5000000.0)
        self.assertNotIn('_perp', derived['market'])
        packet={'ts_ms':2000,'derived':derived}
        mw.add_histories(packet, {'ts_ms':1000,'derived':{'short_history':{'open_interest':[4800000.0],'funding_rate':[0.00008]}}})
        hist=packet['derived']['short_history']
        self.assertEqual(hist['open_interest'], [4800000.0, 5000000.0])
        self.assertEqual(hist['funding_rate'], [0.00008, 0.0001])

    def test_collect_binance_perp_fetch_failure_does_not_break_source(self):
        def fake_http(url, **_kwargs):
            if 'premiumIndex' in url or 'openInterest' in url:
                raise RuntimeError('perp down')
            kl=[]
            for i in range(96):
                close=60+i*0.05
                kl.append([0, str(close), str(close+0.1), str(close-0.1), str(close), "10", 0, str(1000+i), 1, "5", "500", "0"])
            return kl
        old=mw.ROOT
        with tempfile.TemporaryDirectory() as td:
            mw.ROOT=Path(td); (mw.ROOT/'config').mkdir()
            (mw.ROOT/'config/trading_limits.json').write_text(json.dumps({'market_data':{'binance_symbol':'HYPEUSDT','binance_market':'futures_usdm'}}))
            with mock.patch.object(mw, 'http_json', side_effect=fake_http), mock.patch.object(mw, 'cached_daily_htf', return_value=None):
                data=mw.collect_binance()
                src=mw.source_result('market_data', lambda: data)
        mw.ROOT=old
        self.assertTrue(src['ok'])
        self.assertIsNotNone(data['rsi']['current'])
        self.assertIsNone(data['_perp']['lastFundingRate'])
        self.assertIsNone(data['_perp']['openInterest'])
        perp=mw.derive_packet({'market_data':src,'jupiter':{'ok':False},'meteora':{'ok':False},'pool_market':{'ok':False},'rpc_wallet_public':{'ok':False}}, [])['market']['perp']
        self.assertIsNone(perp['funding_rate'])
        self.assertIsNone(perp['open_interest'])
if __name__=='__main__': unittest.main()
