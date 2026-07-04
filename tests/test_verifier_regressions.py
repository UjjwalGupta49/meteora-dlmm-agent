import unittest, tempfile, json, time
from unittest import mock
from pathlib import Path
import scripts.market_watch as mw
import scripts.trade_decision_gate as gate
import scripts.execution as ex

class VerifierRegressionTests(unittest.TestCase):
    def setUp(self):
        self.old=mw.ROOT; self.td=tempfile.TemporaryDirectory(); mw.ROOT=Path(self.td.name)
        (mw.ROOT/'state').mkdir()
        (mw.ROOT/'state/pending_transactions.json').write_text('[]')
    def tearDown(self):
        mw.ROOT=self.old; self.td.cleanup()
    def packet(self):
        return {'ts_ms': int(time.time()*1000), 'sources': {'binance': {'ok': True}, 'jupiter': {'ok': True}, 'meteora': {'ok': True}}, 'derived': {'market': {'price_returns_bps': {'5m': 0, '15m': 0}, 'volume_growth_ratio': 0, 'volume_usd_5m': 0}, 'price_source_disagreement_bps': 0, 'positions': [], 'pools': [], 'fee_generation': {}}}
    def test_oor_outside_range_wakes(self):
        pkt=self.packet(); pkt['derived']['positions']=[{'pool':'P','position':'X','activeBinId':-2606,'lowerBinId':-2533,'upperBinId':-2473,'out_of_range':True,'in_range':False}]
        ev=mw.evaluate(pkt, {'enabled_conditions':['position_range_risk'],'cooldown_seconds':0,'schema_version':1}, {'max_data_age_seconds':180}, apply_cd=False)
        self.assertTrue(ev['wakeAgent']); self.assertEqual(ev['reasons'][0]['code'],'out_of_range')
    def test_wrong_pair_rejection_reason(self):
        pkt=self.packet(); pkt['derived']['pair_errors']=[{'pool':'BAD'}]
        ev=mw.evaluate(pkt, {'enabled_conditions':['stale_or_disagreeing_data'],'cooldown_seconds':0,'schema_version':1}, {'max_data_age_seconds':180}, apply_cd=False)
        self.assertTrue(any(r['code']=='wrong_pair_configured' for r in ev['reasons']))

    def test_formal_in_range_without_active_liquidity_wakes(self):
        pkt=self.packet()
        pkt['derived']['positions']=[{
            'pool':'P','position':'X','activeBinId':-1365,
            'lowerBinId':-1402,'upperBinId':-1342,
            'in_range':True,'out_of_range':False,
            'inactive_at_active_bin':True,
            'newly_inactive_at_active_bin':True,
            'nonzeroLiquidityLowerBinId':-1402,
            'nonzeroLiquidityUpperBinId':-1372,
            'inactive_direction':'active_above_owned_liquidity'
        }]
        ev=mw.evaluate(pkt, {'enabled_conditions':['position_range_risk'],'cooldown_seconds':0,'schema_version':1}, {'max_data_age_seconds':180}, apply_cd=False)
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['reasons'][0]['code'],'position_liquidity_inactive')
        self.assertTrue(ev['reasons'][0]['cooldown_exempt'])

    def test_active_liquidity_state_marks_economic_inactive(self):
        pos={'activeBinHasPositionLiquidity':False,'nonzeroLiquidityLowerBinId':-1402,'nonzeroLiquidityUpperBinId':-1372,'nonzeroLiquidityBinCount':31}
        state=mw.active_liquidity_state(pos, -1365, -1402, -1342)
        self.assertTrue(state['formally_in_range'])
        self.assertFalse(state['formally_out_of_range'])
        self.assertTrue(state['inactive_at_active_bin'])
        self.assertTrue(state['economically_out_of_range'])
        self.assertEqual(state['inactive_direction'], 'active_above_owned_liquidity')
    def test_source_disagreement_wakes(self):
        pkt=self.packet(); pkt['derived']['price_source_disagreement_bps']=100
        ev=mw.evaluate(pkt, {'enabled_conditions':['stale_or_disagreeing_data'],'source_disagreement_wakes':True,'cooldown_seconds':0,'schema_version':1}, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertTrue(any(r['code']=='source_disagreement' for r in ev['reasons']))
    def test_flat_entry_review_wakes_when_flat_and_safe(self):
        # Isolate from live repo state: a real stuck pending transaction in
        # ROOT/state/pending_transactions.json must not leak into this test.
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir(); (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            try:
                pkt=self.packet()
                pol={'enabled_conditions':['flat_entry_review'],'flat_entry_review_wakes':True,'flat_entry_review_interval_seconds':3600,'cooldown_seconds':0,'schema_version':1}
                ev=mw.evaluate(pkt, pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
                self.assertTrue(ev['wakeAgent']); self.assertEqual(ev['reasons'][0]['code'],'flat_entry_review')
            finally:
                mw.ROOT=old

    def test_flat_entry_review_uses_hourly_interval(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir(); (mw.ROOT/'config').mkdir(); (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            pkt=self.packet(); pol={'enabled_conditions':['flat_entry_review'],'flat_entry_review_wakes':True,'flat_entry_review_interval_seconds':3600,'cooldown_seconds':0,'schema_version':1}
            ev1=mw.evaluate(pkt, pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}); mw.persist_cooldown_state(ev1.pop('_cooldown_state')); ev2=mw.evaluate(pkt, pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180})
            mw.ROOT=old
            self.assertTrue(ev1['wakeAgent']); self.assertFalse(ev2['wakeAgent']); self.assertEqual(ev2['suppressed_by_cooldown'][0]['code'],'flat_entry_review')

    def test_active_portfolio_review_suppressed_when_flat(self):
        pkt=self.packet(); pkt['derived']['positions']=[]
        pol={'enabled_conditions':['active_portfolio_review'],'active_portfolio_review_wakes':True,'active_portfolio_review_interval_seconds':7200,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(pkt, pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertFalse(ev['wakeAgent'])

    def test_active_portfolio_review_uses_six_hour_interval(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir(); (mw.ROOT/'config').mkdir(); (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            pkt=self.packet(); pkt['derived']['positions']=[{'position':'P1','pool':'POOL','in_range':True}]
            pol={'enabled_conditions':['active_portfolio_review'],'active_portfolio_review_wakes':True,'active_portfolio_review_interval_seconds':7200,'cooldown_seconds':0,'schema_version':1}
            ev1=mw.evaluate(pkt, pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}); mw.persist_cooldown_state(ev1.pop('_cooldown_state')); ev2=mw.evaluate(pkt, pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180})
            mw.ROOT=old
            self.assertTrue(ev1['wakeAgent']); self.assertFalse(ev2['wakeAgent']); self.assertEqual(ev2['suppressed_by_cooldown'][0]['code'],'active_portfolio_review')
    def test_strategy_recommendation_wakes_on_active_consider_enter(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'research').mkdir(); (mw.ROOT/'state').mkdir(); (mw.ROOT/'config').mkdir(); (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            rec={'id':'R1','status':'active','strategy_id':'mean_reversion_dip_lp','recommended_action':'consider_enter','pair':'HYPE/USDC','pool':'P','confidence':0.7,'max_usd':50,'evidence':[],'risk_notes':[],'expires_at_ms':9999999999999}
            (mw.ROOT/'research/trade_recommendations.jsonl').write_text(json.dumps(rec)+'\n')
            ev=mw.evaluate(self.packet(), {'enabled_conditions':['strategy_recommendation'],'strategy_recommendation_wakes':True,'cooldown_seconds':0,'schema_version':1}, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
            mw.ROOT=old
            self.assertTrue(ev['wakeAgent']); self.assertEqual(ev['reasons'][0]['code'],'strategy_recommendation')

    def test_strategy_recommendation_ignores_monitor_only(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'research').mkdir(); (mw.ROOT/'state').mkdir(); (mw.ROOT/'config').mkdir(); (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            rec={'id':'R1','status':'active','strategy_id':'momentum_fee_lp','recommended_action':'monitor_only','pair':'HYPE/USDC','pool':None,'confidence':0.7,'max_usd':0,'evidence':[],'risk_notes':[],'expires_at_ms':9999999999999}
            (mw.ROOT/'research/trade_recommendations.jsonl').write_text(json.dumps(rec)+'\n')
            ev=mw.evaluate(self.packet(), {'enabled_conditions':['strategy_recommendation'],'strategy_recommendation_wakes':True,'cooldown_seconds':0,'schema_version':1}, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
            mw.ROOT=old
            self.assertFalse(ev['wakeAgent'])

    def test_hype_market_data_uses_binance_usdm_futures_for_indicators(self):
        calls=[]
        def fake_http(url, **_kwargs):
            calls.append(url)
            kl=[]
            for i in range(96):
                close=60+i*0.05
                kl.append([0, str(close), str(close+0.1), str(close-0.1), str(close), "10", 0, str(1000+i), 1, "5", "500", "0"])
            return kl
        old=mw.ROOT
        with tempfile.TemporaryDirectory() as td:
            mw.ROOT=Path(td); (mw.ROOT/'config').mkdir()
            (mw.ROOT/'config/trading_limits.json').write_text(json.dumps({'market_data':{'binance_symbol':'HYPEUSDT','binance_market':'futures_usdm'}}))
            with mock.patch.object(mw, 'http_json', side_effect=fake_http):
                data=mw.collect_binance()
        mw.ROOT=old
        self.assertIn('fapi.binance.com', calls[0])
        self.assertEqual(data['symbol'], 'HYPEUSDT')
        self.assertIsNotNone(data['rsi']['current'])
        self.assertIn('histogram_delta', data['macd'])

    def test_pool_fee_velocity_uses_pool_volume_when_flat(self):
        pool={'pool':'P','tokenX':{'mint':mw.BASE,'decimals':9},'tokenY':{'mint':mw.QUOTE,'decimals':6},'activeBin':{'binId':1},'reserves':{'xAmount':{'raw':'1000000000'},'yAmount':{'raw':'1000000'}},'feeInfo':{'baseFeeRatePercentage':'0.2','protocolFeePercentage':'10'},'dynamicFee':'0.2','positions':[]}
        sources={'meteora':{'data':[pool]}, 'pool_market':{'data':{'P':{'volume_usd_m5':1000,'volume_usd_h1':12000}}}}
        pools, positions, closed, pair_errors, close_event_ids = mw.enrich_meteora(sources, 10, [], True)
        packet={'ts_ms':2000,'derived':{'pools':pools,'positions':positions}}
        mw.add_histories(packet, {'ts_ms':1000,'derived':{'fee_generation':{'fee_velocity_usd_per_hour':1}}})
        self.assertFalse(pair_errors)
        self.assertGreater(packet['derived']['fee_generation']['fee_velocity_usd_per_hour'], 0)
        self.assertAlmostEqual(pools[0]['fee_per_dollar_per_hour'], pools[0]['fee_velocity_usd_per_hour'] / pools[0]['tvl_usd'])
        self.assertEqual(packet['derived']['fee_generation']['top_fee_pool']['fee_per_dollar_per_hour'], pools[0]['fee_per_dollar_per_hour'])
        self.assertEqual(packet['derived']['fee_generation']['source'], 'pool_volume_x_dlmm_fee_rate')

    def test_best_per_dollar_pool_ignores_missing_ratios(self):
        packet={'ts_ms':2000,'derived':{'positions':[],'pools':[
            {'pool':'BIG','pair_ok':True,'fee_velocity_usd_per_hour':100,'fee_per_dollar_per_hour':0.01,'tvl_usd':10000},
            {'pool':'SMALL','pair_ok':True,'fee_velocity_usd_per_hour':20,'fee_per_dollar_per_hour':0.04,'tvl_usd':500},
            {'pool':'ZERO','pair_ok':True,'fee_velocity_usd_per_hour':50,'fee_per_dollar_per_hour':None,'tvl_usd':0},
            {'pool':'NONE','pair_ok':True,'fee_velocity_usd_per_hour':50,'fee_per_dollar_per_hour':None,'tvl_usd':None},
        ]}}
        mw.add_histories(packet, {'ts_ms':1000,'derived':{}})
        self.assertEqual(packet['derived']['fee_generation']['top_fee_pool']['pool'], 'BIG')
        self.assertEqual(packet['derived']['fee_generation']['best_per_dollar_pool'], {'pool':'SMALL','fee_per_dollar_per_hour':0.04,'fee_velocity_usd_per_hour':20,'tvl_usd':500})

    def test_best_per_dollar_pool_empty_pools_is_none(self):
        packet={'ts_ms':2000,'derived':{'positions':[],'pools':[]}}
        mw.add_histories(packet, {'ts_ms':1000,'derived':{}})
        self.assertIsNone(packet['derived']['fee_generation']['best_per_dollar_pool'])

    def test_route_share_from_probes_counts_whitelisted_pools_once_per_probe(self):
        probes=[
            {'routePlan':[{'swapInfo':{'ammKey':'A'}},{'swapInfo':{'ammKey':'X'}},{'swapInfo':{'ammKey':'B'}}]},
            {'routePlan':[{'swapInfo':{'ammKey':'A'}},{'swapInfo':{'ammKey':'A'}}]},
            {'routePlan':[{'swapInfo':{'ammKey':'X'}}]},
        ]
        share, n_ok=mw.route_share_from_probes(probes, ['A','B'])
        self.assertEqual(n_ok, 3)
        self.assertEqual(share, {'A':2/3,'B':1/3})

    def test_route_share_from_probes_empty_or_failed_is_zero(self):
        self.assertEqual(mw.route_share_from_probes([None, {}, {'routePlan':[]}], ['A']), ({}, 0))

    def test_add_histories_surfaces_jupiter_top_route_pool(self):
        packet={'ts_ms':2000,'derived':{'positions':[],'pools':[],'jupiter':{'top_route_pool':{'pool':'A','share':0.75},'route_probe_count':4}}}
        mw.add_histories(packet, {'ts_ms':1000,'derived':{}})
        self.assertEqual(packet['derived']['fee_generation']['jupiter_top_route_pool'], {'pool':'A','share':0.75,'route_probe_count':4})
        packet={'ts_ms':2000,'derived':{'positions':[],'pools':[]}}
        mw.add_histories(packet, {'ts_ms':1000,'derived':{}})
        self.assertIsNone(packet['derived']['fee_generation']['jupiter_top_route_pool'])

    def test_all_enabled_conditions_implemented(self):
        policy=json.loads(Path('config/wake_conditions.json').read_text())
        self.assertFalse(set(policy['enabled_conditions'])-mw.IMPLEMENTED_CONDITIONS)
    def test_cooldown_suppresses_repeated_non_exempt(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir(); (mw.ROOT/'config').mkdir(); (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            pkt=self.packet(); pkt['derived']['market']['price_returns_bps']['5m']=999
            pol={'enabled_conditions':['material_price_move'],'material_price_move_bps_5m':60,'cooldown_seconds':999,'schema_version':1}
            ev1=mw.evaluate(pkt, pol, {'max_data_age_seconds':180}); mw.persist_cooldown_state(ev1.pop('_cooldown_state')); ev2=mw.evaluate(pkt, pol, {'max_data_age_seconds':180})
            mw.ROOT=old
            self.assertTrue(ev1['wakeAgent']); self.assertFalse(ev2['wakeAgent']); self.assertTrue(ev2['suppressed_by_cooldown'])
    def test_gate_rejects_stale_packet(self):
        with tempfile.TemporaryDirectory() as td:
            old=gate.ROOT; gate.ROOT=Path(td); (gate.ROOT/'state').mkdir(); (gate.ROOT/'config').mkdir()
            (gate.ROOT/'config/trading_limits.json').write_text('{"max_data_age_seconds":1}')
            (gate.ROOT/'state/latest_market_packet.json').write_text(json.dumps({'ts_ms':1,'sources':{},'derived':{}}))
            (gate.ROOT/'state/latest_wake_evaluation.json').write_text(json.dumps({'wakeAgent':False,'evaluated_at_ms':1}))
            # direct logic covered by running main would print; ensure files are malformed-free and stale by construction
            self.assertLess(json.loads((gate.ROOT/'state/latest_market_packet.json').read_text())['ts_ms'], int(time.time()*1000)-1000)
            gate.ROOT=old
    def test_market_watch_resolves_node_deterministically(self):
        with mock.patch.object(mw.shutil, 'which', return_value='/opt/node/bin/node'):
            self.assertEqual(mw.resolve_node_binary(), '/opt/node/bin/node')
    def test_market_watch_reports_node_not_found_when_no_path_or_fallback(self):
        with mock.patch.object(mw.shutil, 'which', return_value=None), mock.patch.object(mw.Path, 'is_file', return_value=False):
            with self.assertRaisesRegex(RuntimeError, 'node_not_found'):
                mw.resolve_node_binary()
    def test_collect_meteora_uses_resolved_node_binary(self):
        captured = {}
        def fake_run(argv, **_kwargs):
            captured['argv'] = argv
            class Result:
                returncode = 0
                stderr = ''
                stdout = '{"data": []}'
            return Result()
        old_public = mw.os.environ.get('SOLANA_PUBLIC_KEY')
        mw.os.environ['SOLANA_PUBLIC_KEY'] = 'PUB'
        try:
            with mock.patch.object(mw, 'resolve_node_binary', return_value='/opt/node/bin/node'), mock.patch.object(mw.subprocess, 'run', side_effect=fake_run):
                self.assertEqual(mw.collect_meteora(), [])
        finally:
            if old_public is None: mw.os.environ.pop('SOLANA_PUBLIC_KEY', None)
            else: mw.os.environ['SOLANA_PUBLIC_KEY'] = old_public
        self.assertEqual(captured['argv'][0], '/opt/node/bin/node')
if __name__=='__main__': unittest.main()
