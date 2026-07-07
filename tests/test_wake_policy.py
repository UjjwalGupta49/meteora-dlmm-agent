
import unittest, tempfile, json, os, shutil
from unittest import mock
from pathlib import Path
import importlib
import scripts.market_watch as mw
import scripts.replay_wake_policy as replay
class WakePolicyTests(unittest.TestCase):
    def setUp(self):
        self.old=mw.ROOT; self.td=tempfile.TemporaryDirectory(); mw.ROOT=Path(self.td.name)
        (mw.ROOT/'state').mkdir()
        (mw.ROOT/'state/pending_transactions.json').write_text('[]')
    def tearDown(self):
        mw.ROOT=self.old; self.td.cleanup()
    def make_packet(self):
        return {'sources': {'binance': {'ok': True, 'data': {}}, 'jupiter': {'ok': True, 'data': {}}, 'meteora': {'ok': True, 'data': []}}, 'derived': {'market': {'price_returns_bps': {'5m': 100}, 'volume_growth_ratio': 1.0}, 'price_source_disagreement_bps': 1}}
    def _healthy_book_position(self, **overrides):
        pos={'position':'P1','pool':'POOL','in_range':True,'active_liquidity_in_range':True,'economically_out_of_range':False,'newly_out_of_range':False,'newly_inactive_at_active_bin':False}
        pos.update(overrides)
        return pos
    def _healthy_book_packet(self, positions=None):
        pkt=self.make_packet()
        pkt['derived']['pair_errors']=[]
        pkt['derived']['positions']=positions if positions is not None else [self._healthy_book_position()]
        pkt['derived']['market']['volume_growth_ratio']=3.0
        pkt['derived']['market']['volume_usd_5m']=20000
        return pkt
    def _healthy_book_policy(self, include_window=True, enabled=None):
        pol={'enabled_conditions':enabled or ['material_price_move','volume_growth'],'cooldown_seconds':0,'schema_version':1,'material_price_move_bps_5m':60,'volume_growth_ratio':2.0,'volume_min_usd_5m':10000}
        if include_window: pol['healthy_book_coalesce_seconds']=5400
        return pol
    def _write_recent_agent_wake(self, now, delta_ms=1000):
        (mw.ROOT/'state/wake_condition_state.json').write_text(json.dumps({'last_agent_wake_ms':now-delta_ms}))
    def test_material_price_wakes(self):
        ev=mw.evaluate(self.make_packet(), {'enabled_conditions':['material_price_move'], 'material_price_move_bps_5m':60}, {'max_data_age_seconds':180})
        self.assertTrue(ev['wakeAgent'])
    def test_false_without_conditions(self):
        ev=mw.evaluate(self.make_packet(), {'enabled_conditions':[], 'material_price_move_bps_5m':60}, {'max_data_age_seconds':180})
        self.assertFalse(ev['wakeAgent'])
    def test_healthy_book_recent_opportunistic_wake_coalesces(self):
        now=1_700_000_000_000; self._write_recent_agent_wake(now)
        with mock.patch.object(mw, 'now_ms', return_value=now):
            ev=mw.evaluate(self._healthy_book_packet(), self._healthy_book_policy(), {'max_data_age_seconds':180})
        self.assertFalse(ev['wakeAgent'])
        self.assertEqual({r['code'] for r in ev['suppressed_by_healthy_book']}, {'material_price_move','volume_growth'})
        self.assertEqual(ev['reasons'], [])
        self.assertEqual(ev.get('_cooldown_state'), {})
    def test_healthy_book_stale_agent_wake_passes_heartbeat(self):
        now=1_700_000_000_000; self._write_recent_agent_wake(now, delta_ms=5400*1000+1)
        with mock.patch.object(mw, 'now_ms', return_value=now):
            ev=mw.evaluate(self._healthy_book_packet(), self._healthy_book_policy(), {'max_data_age_seconds':180})
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['suppressed_by_healthy_book'], [])
    def test_healthy_book_mixed_risk_reason_does_not_coalesce(self):
        now=1_700_000_000_000; self._write_recent_agent_wake(now)
        pos=self._healthy_book_position(edge_distance_bps=20, edge_pct=10.0)
        policy=self._healthy_book_policy(enabled=['material_price_move','volume_growth','position_range_risk'])
        policy['position_near_edge_bps']=40
        with mock.patch.object(mw, 'now_ms', return_value=now):
            ev=mw.evaluate(self._healthy_book_packet([pos]), policy, {'max_data_age_seconds':180})
        self.assertTrue(ev['wakeAgent'])
        self.assertIn('position_near_edge', {r['code'] for r in ev['reasons']})
        self.assertEqual(ev['suppressed_by_healthy_book'], [])
    def test_healthy_book_unhealthy_position_does_not_coalesce(self):
        now=1_700_000_000_000; self._write_recent_agent_wake(now)
        pos=self._healthy_book_position(economically_out_of_range=True)
        with mock.patch.object(mw, 'now_ms', return_value=now):
            ev=mw.evaluate(self._healthy_book_packet([pos]), self._healthy_book_policy(), {'max_data_age_seconds':180})
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['suppressed_by_healthy_book'], [])
    def test_healthy_book_active_pending_does_not_coalesce(self):
        now=1_700_000_000_000; self._write_recent_agent_wake(now)
        (mw.ROOT/'state/pending_transactions.json').write_text(json.dumps([{'idempotency_key':'op1','status':'submitted'}]))
        with mock.patch.object(mw, 'now_ms', return_value=now):
            ev=mw.evaluate(self._healthy_book_packet(), self._healthy_book_policy(), {'max_data_age_seconds':180})
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['suppressed_by_healthy_book'], [])
    def test_healthy_book_config_absent_does_not_coalesce(self):
        now=1_700_000_000_000; self._write_recent_agent_wake(now)
        with mock.patch.object(mw, 'now_ms', return_value=now):
            ev=mw.evaluate(self._healthy_book_packet(), self._healthy_book_policy(include_window=False), {'max_data_age_seconds':180})
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['suppressed_by_healthy_book'], [])
    def test_healthy_book_replay_mode_does_not_coalesce(self):
        now=1_700_000_000_000
        policy=self._healthy_book_policy()
        policy['_transient_wake_condition_state']={'last_agent_wake_ms':now-1000}
        with mock.patch.object(mw, 'now_ms', return_value=now):
            ev=mw.evaluate(self._healthy_book_packet(), policy, {'max_data_age_seconds':180}, external_state=False)
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['suppressed_by_healthy_book'], [])
    def test_compact_context_regime_is_none_in_replay_mode(self):
        ev=mw.evaluate(self.make_packet(), {'enabled_conditions':['material_price_move'], 'material_price_move_bps_5m':60}, {'max_data_age_seconds':180}, apply_cd=False, external_state=False)
        self.assertIsNone(ev['compact_context']['regime'])
    def test_compact_context_includes_inventory(self):
        pkt=self.make_packet()
        pkt['derived']['hype_price_usd']=50.0
        pkt['derived']['wallet']={'usdc_balance':100.0,'hype_balance':1.0}
        pkt['derived']['positions']=[{'position':'P1','pool':'POOL','tokenX_ui':2.0,'tokenY_ui':50.0,'value_usd':150.0,'claimable_fee_usd':5.0}]
        pkt['derived']['inventory']=mw.derived_inventory(pkt['derived']['wallet'], pkt['derived']['positions'], 50.0)
        ev=mw.evaluate(pkt, {'enabled_conditions':[], 'cooldown_seconds':0, 'schema_version':1}, {'max_data_age_seconds':180}, apply_cd=False)
        inv=ev['compact_context']['inventory']
        self.assertEqual(set(inv.keys()), {'hype_exposure_usd','usdc_exposure_usd','hype_share_pct','inventory_gap_pct'})
        self.assertAlmostEqual(inv['hype_exposure_usd'], 150.0)
        self.assertAlmostEqual(inv['usdc_exposure_usd'], 150.0)
        self.assertAlmostEqual(inv['hype_share_pct'], round(100 * 150.0 / 305.0, 2))
        self.assertAlmostEqual(inv['inventory_gap_pct'], round(100 - inv['hype_share_pct'], 2))
    def test_compact_context_perp_fields(self):
        pkt=self.make_packet()
        pkt['derived']['market']['perp']={'funding_rate':0.00005,'basis_bps':12.5,'open_interest':5240000.0}
        pkt['derived']['short_history']={'open_interest':[5000000.0,5240000.0],'funding_rate':[0.00004,0.00005]}
        ev=mw.evaluate(pkt, {'enabled_conditions':[], 'cooldown_seconds':0}, {'max_data_age_seconds':180}, apply_cd=False, external_state=False)
        perp=ev['compact_context']['perp']
        self.assertEqual(perp['funding_rate'], 0.00005)
        self.assertEqual(perp['basis_bps'], 12.5)
        self.assertAlmostEqual(perp['oi_change_pct'], 4.8)
    def test_compact_context_perp_oi_change_none_without_history(self):
        pkt=self.make_packet()
        pkt['derived']['market']['perp']={'funding_rate':None,'basis_bps':None,'open_interest':None}
        ev=mw.evaluate(pkt, {'enabled_conditions':[], 'cooldown_seconds':0}, {'max_data_age_seconds':180}, apply_cd=False, external_state=False)
        perp=ev['compact_context']['perp']
        self.assertIsNone(perp['funding_rate'])
        self.assertIsNone(perp['basis_bps'])
        self.assertIsNone(perp['oi_change_pct'])
    def test_invalidation_breach_before_threshold(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir()
            (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            now=1_700_000_000_000
            (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'max_econ_oor_hours': 2.0, 'econ_oor_since_ms': now - 3600000}}))
            pkt={'derived': {'positions': [{'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': True}]}}
            pol={'enabled_conditions': ['invalidation_breach'], 'cooldown_seconds': 0, 'schema_version': 1}
            try:
                with mock.patch.object(mw, 'now_ms', return_value=now):
                    ev=mw.evaluate(pkt, pol, {'max_data_age_seconds': 180}, external_state=True)
                self.assertFalse(any(r.get('code') == 'invalidation_breach' for r in ev['reasons']))
            finally:
                mw.ROOT=old
    def test_invalidation_breach_after_threshold(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir()
            (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            now=1_700_000_000_000
            (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'max_econ_oor_hours': 2.0, 'econ_oor_since_ms': now - 3 * 3600000}}))
            pkt={'derived': {'positions': [{'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': True}]}}
            pol={'enabled_conditions': ['invalidation_breach'], 'cooldown_seconds': 0, 'schema_version': 1}
            try:
                with mock.patch.object(mw, 'now_ms', return_value=now):
                    ev=mw.evaluate(pkt, pol, {'max_data_age_seconds': 180}, external_state=True)
                breach=[r for r in ev['reasons'] if r.get('code') == 'invalidation_breach']
                self.assertEqual(len(breach), 1)
                self.assertEqual(breach[0]['position'], 'POS1')
                self.assertGreaterEqual(breach[0]['hours_breached'], 2.0)
                self.assertEqual(breach[0]['severity'], 'high')
                self.assertTrue(breach[0]['cooldown_exempt'])
            finally:
                mw.ROOT=old
    def test_invalidation_breach_first_crossing_bypasses_cooldown(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir()
            (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            now=1_700_000_000_000
            (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'max_econ_oor_hours': 2.0, 'econ_oor_since_ms': now - 3 * 3600000}}))
            fp=mw.fingerprint({'code': 'invalidation_breach', 'position': 'POS1', 'pool': 'P1', 'severity': 'high'})
            (mw.ROOT/'state/wake_cooldowns.json').write_text(json.dumps({fp: now}))
            pkt={'derived': {'positions': [{'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': True}]}}
            pol={'enabled_conditions': ['invalidation_breach'], 'cooldown_seconds': 3600, 'schema_version': 1}
            try:
                with mock.patch.object(mw, 'now_ms', return_value=now):
                    ev=mw.evaluate(pkt, pol, {'max_data_age_seconds': 180}, external_state=True)
                self.assertTrue(ev['wakeAgent'])
                breach=[r for r in ev['reasons'] if r.get('code') == 'invalidation_breach']
                self.assertEqual(len(breach), 1)
                self.assertTrue(breach[0]['cooldown_exempt'])
            finally:
                mw.ROOT=old
    def test_invalidation_breach_persistent_cooled_after_onset(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir()
            (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            now=1_700_000_000_000
            (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'max_econ_oor_hours': 2.0, 'econ_oor_since_ms': now - 3 * 3600000}}))
            pkt={'derived': {'positions': [{'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': True}]}}
            pol={'enabled_conditions': ['invalidation_breach'], 'cooldown_seconds': 3600, 'schema_version': 1}
            try:
                with mock.patch.object(mw, 'now_ms', return_value=now):
                    first=mw.evaluate(pkt, pol, {'max_data_age_seconds': 180}, external_state=True)
                breach=[r for r in first['reasons'] if r.get('code') == 'invalidation_breach'][0]
                fp=mw.fingerprint(breach)
                mw.persist_invalidation_registry(first.pop('_invalidation_registry_state', None))
                mw.persist_cooldown_state(first.pop('_cooldown_state'))
                with mock.patch.object(mw, 'now_ms', return_value=now + 300000):
                    second=mw.evaluate(pkt, pol, {'max_data_age_seconds': 180}, external_state=True)
                self.assertFalse(second['wakeAgent'])
                self.assertEqual(second['suppressed_by_cooldown'][0]['code'], 'invalidation_breach')
                with mock.patch.object(mw, 'now_ms', return_value=now + 3600001):
                    third=mw.evaluate(pkt, pol, {'max_data_age_seconds': 180}, external_state=True)
                self.assertTrue(third['wakeAgent'])
                third_breach=[r for r in third['reasons'] if r.get('code') == 'invalidation_breach'][0]
                self.assertFalse(third_breach['cooldown_exempt'])
                self.assertEqual(mw.fingerprint(third_breach), fp)
            finally:
                mw.ROOT=old
    def test_invalidation_breach_cleared_when_back_in_range(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td); (mw.ROOT/'state').mkdir()
            (mw.ROOT/'state/pending_transactions.json').write_text('[]')
            now=1_700_000_000_000
            (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'max_econ_oor_hours': 2.0, 'econ_oor_since_ms': now - 3 * 3600000, 'breached_ms': now - 3600000}}))
            pkt={'derived': {'positions': [{'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': False}]}}
            pol={'enabled_conditions': ['invalidation_breach'], 'cooldown_seconds': 0, 'schema_version': 1}
            try:
                with mock.patch.object(mw, 'now_ms', return_value=now):
                    ev=mw.evaluate(pkt, pol, {'max_data_age_seconds': 180}, external_state=True)
                mw.persist_invalidation_registry(ev.pop('_invalidation_registry_state', None))
                self.assertFalse(any(r.get('code') == 'invalidation_breach' for r in ev['reasons']))
                reg=json.loads((mw.ROOT/'state/invalidation_registry.json').read_text())
                self.assertNotIn('econ_oor_since_ms', reg['POS1'])
                self.assertNotIn('breached_ms', reg['POS1'])
            finally:
                mw.ROOT=old
    def test_low_velocity_clock_stamps_once(self):
        now=1_700_000_000_000
        limits={'invalidation_enforcement': {'min_position_fee_velocity_usd_per_hour': 0.002}}
        pos={'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': False, 'position_fee_velocity_usd_per_hour': 0.001}
        _, reg=mw.track_invalidation_breaches([pos], now, limits)
        self.assertEqual(reg['POS1']['low_velocity_since_ms'], now)
        (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps(reg))
        _, reg2=mw.track_invalidation_breaches([pos], now + 3600000, limits)
        self.assertIsNone(reg2)

    def test_low_velocity_clock_clears_on_recovery(self):
        now=1_700_000_000_000
        (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'low_velocity_since_ms': now - 3600000}}))
        limits={'invalidation_enforcement': {'min_position_fee_velocity_usd_per_hour': 0.002}}
        pos={'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': False, 'position_fee_velocity_usd_per_hour': 0.002}
        _, reg=mw.track_invalidation_breaches([pos], now, limits)
        self.assertNotIn('low_velocity_since_ms', reg['POS1'])

    def test_missing_velocity_leaves_low_velocity_clock_untouched(self):
        now=1_700_000_000_000
        original={'POS1': {'low_velocity_since_ms': now - 3600000}}
        (mw.ROOT/'state/invalidation_registry.json').write_text(json.dumps(original))
        pos={'position': 'POS1', 'pool': 'P1', 'economically_out_of_range': False}
        _, reg=mw.track_invalidation_breaches([pos], now, {'invalidation_enforcement': {}})
        self.assertIsNone(reg)
        self.assertEqual(json.loads((mw.ROOT/'state/invalidation_registry.json').read_text()), original)
    def test_invalid_policy_falls_back(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td)
            (mw.ROOT/'config').mkdir(); (mw.ROOT/'state').mkdir()
            (mw.ROOT/'config/wake_conditions.json').write_text('{"enabled_conditions":"bad"}')
            (mw.ROOT/'state/wake_conditions.last_good.json').write_text(json.dumps({'schema_version':1,'enabled_conditions':[],'cooldown_seconds':0}))
            try:
                pol,err=mw.load_policy(); self.assertEqual(pol['enabled_conditions'], []); self.assertIn('invalid_config_fallback', err)
            finally: mw.ROOT=old
    def test_legacy_bare_int_cooldown_state_is_read(self):
        reason={'code':'out_of_range','pool':'P','position':'A','severity':'high'}
        fp=mw.fingerprint(reason)
        policy={'schema_version':1,'enabled_conditions':['position_range_risk'],'cooldown_seconds':3600,'persistent_cooldown_max_multiplier':8}
        kept,suppressed,state=mw.apply_cooldown([reason], policy, 1_000_000_000_000+3600*1000, {fp:1_000_000_000_000})
        self.assertEqual([r['code'] for r in kept], ['out_of_range'])
        self.assertEqual(suppressed, [])
        self.assertEqual(state[fp]['streak'], 1)
    def _review_packet(self, positions=None, wallet_usdc=150.0):
        pkt=self.make_packet()
        pkt['sources']={'market_data':{'ok':True,'data':{}},'jupiter':{'ok':True,'data':{}},'meteora':{'ok':True,'data':[]},'rpc_wallet_public':{'ok':True,'data':{}}}
        pkt['derived']['positions']=positions if positions is not None else [{'position':'P1','pool':'POOL','in_range':True}]
        pkt['derived']['wallet']={'usdc_balance':wallet_usdc}
        pkt['derived']['price_source_disagreement_bps']=0
        return pkt
    def _entry_policy(self):
        return {'enabled_conditions':['entry_opportunity'],'cooldown_seconds':3600,'schema_version':1,'entry_opportunity_margin_neutral':1.5,'entry_opportunity_margin_bear':2.5,'entry_opportunity_reference_range_pct':1.2,'entry_opportunity_horizon_hours':6,'entry_opportunity_min_usd':25}
    def _entry_packet(self, wallet_usdc=100.0, fee_velocity=5.0, active_depth=100.0, bin_step=20, return_7d_pct=0.0, include_htf=True):
        pkt=self._review_packet(positions=[], wallet_usdc=wallet_usdc)
        pkt['derived']['pools']=[{'pool':'POOL','pair_ok':True,'fee_velocity_usd_per_hour':fee_velocity,'active_bin_depth_usd':active_depth,'binStep':bin_step}]
        if include_htf:
            pkt['derived']['market']['htf']={'return_7d_pct':return_7d_pct}
        return pkt
    def _entry_eval(self, pkt, policy, now):
        with mock.patch.object(mw, 'now_ms', return_value=now):
            return mw.evaluate(pkt, policy, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180,'max_usd_per_position':100}, apply_cd=False)
    def test_entry_opportunity_emits_after_two_passing_ticks_with_payload(self):
        policy=self._entry_policy(); now=1_700_000_000_000
        first=self._entry_eval(self._entry_packet(), policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        self.assertFalse(any(r.get('code')=='entry_opportunity' for r in first['reasons']))
        second=self._entry_eval(self._entry_packet(), policy, now+300000)
        reasons=[r for r in second['reasons'] if r.get('code')=='entry_opportunity']
        self.assertEqual(len(reasons), 1)
        reason=reasons[0]
        self.assertEqual(reason['pool'], 'POOL')
        self.assertEqual(reason['candidate_usd'], 100.0)
        self.assertAlmostEqual(reason['expected_fee_h'], 0.357143, places=6)
        self.assertEqual(reason['drift_h'], 0.0)
        self.assertEqual(reason['margin'], 1.5)
        self.assertEqual(reason['horizon_hours'], 6)
        self.assertEqual(reason['entry_opportunity_since_ms'], now)
        self.assertEqual(reason['floor_usd'], 25.0)
        self.assertIn('floor_expected_lifetime_edge_usd', reason)
        self.assertIn('min_lifetime_edge_usd', reason)
        self.assertGreaterEqual(reason['floor_expected_lifetime_edge_usd'], reason['min_lifetime_edge_usd'])
    def test_entry_opportunity_one_passing_tick_is_not_emitted_after_clear(self):
        policy=self._entry_policy(); now=1_700_000_000_000
        first=self._entry_eval(self._entry_packet(), policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        clear=self._entry_eval(self._entry_packet(fee_velocity=0.0), policy, now+300000)
        mw.persist_wake_condition_state(clear.pop('_wake_condition_state', None))
        second=self._entry_eval(self._entry_packet(), policy, now+600000)
        self.assertFalse(any(r.get('code')=='entry_opportunity' for r in second['reasons']))
    def test_entry_opportunity_bear_posture_blocks_marginal_case(self):
        policy=self._entry_policy(); now=1_700_000_000_000
        (mw.ROOT/'research').mkdir()
        (mw.ROOT/'research/market_posture.json').write_text(json.dumps({'regime':'bear','valid_until_ms':now+3600000}))
        first=self._entry_eval(self._entry_packet(fee_velocity=3.3), policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        second=self._entry_eval(self._entry_packet(fee_velocity=3.3), policy, now+300000)
        self.assertFalse(any(r.get('code')=='entry_opportunity' for r in second['reasons']))
    def test_entry_opportunity_missing_htf_and_posture_uses_neutral(self):
        policy=self._entry_policy(); now=1_700_000_000_000
        first=self._entry_eval(self._entry_packet(fee_velocity=3.3, include_htf=False), policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        second=self._entry_eval(self._entry_packet(fee_velocity=3.3, include_htf=False), policy, now+300000)
        reason=[r for r in second['reasons'] if r.get('code')=='entry_opportunity'][0]
        self.assertEqual(reason['posture_regime'], 'neutral')
        self.assertEqual(reason['drift_h'], 0.0)
    def test_entry_opportunity_policy_defaults_are_added(self):
        policy=mw.validate_policy({'schema_version':1,'enabled_conditions':['entry_opportunity'],'cooldown_seconds':0})
        for key,value in mw.ENTRY_OPPORTUNITY_DEFAULTS.items():
            self.assertEqual(policy[key], value)
    def test_entry_opportunity_thin_floor_lifetime_edge_blocked_while_horizon_passes(self):
        policy={**self._entry_policy(),'entry_opportunity_min_lifetime_edge_usd':2.0}
        now=1_700_000_000_000
        limits={'max_usd_per_position':100}
        pkt=self._entry_packet(fee_velocity=3.10)
        width_bins=13; depth=100.0; fv=3.10; candidate=100.0; floor=25.0
        fee_h_max=fv*(candidate/width_bins)/(depth+candidate/width_bins)
        fee_h_floor=fv*(floor/width_bins)/(depth+floor/width_bins)
        self.assertGreaterEqual(fee_h_max*6, 0.88*1.5)
        self.assertLess(fee_h_floor*21, 2.0)
        self.assertGreaterEqual(fee_h_max*21, 2.0)
        direct=mw.entry_opportunity_reason(pkt, policy, limits, now)
        self.assertIsNone(direct)
        first=self._entry_eval(pkt, policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        second=self._entry_eval(pkt, policy, now+300000)
        self.assertFalse(any(r.get('code')=='entry_opportunity' for r in second['reasons']))
    def test_entry_opportunity_lowered_floor_lifetime_edge_allows_emit(self):
        policy={**self._entry_policy(),'entry_opportunity_min_lifetime_edge_usd':1.0}
        now=1_700_000_000_000
        limits={'max_usd_per_position':100}
        pkt=self._entry_packet(fee_velocity=3.10)
        direct=mw.entry_opportunity_reason(pkt, policy, limits, now)
        self.assertIsNotNone(direct)
        self.assertGreaterEqual(direct['expected_net_usd'], direct['required_net_usd'])
        self.assertLess(direct['floor_expected_lifetime_edge_usd'], direct['expected_lifetime_edge_usd'])
        self.assertGreaterEqual(direct['floor_expected_lifetime_edge_usd'], direct['min_lifetime_edge_usd'])
        first=self._entry_eval(pkt, policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        second=self._entry_eval(pkt, policy, now+300000)
        reasons=[r for r in second['reasons'] if r.get('code')=='entry_opportunity']
        self.assertEqual(len(reasons), 1)
        reason=reasons[0]
        self.assertEqual(reason['floor_usd'], 25.0)
        self.assertGreaterEqual(reason['floor_expected_lifetime_edge_usd'], reason['min_lifetime_edge_usd'])
        self.assertEqual(reason['lifetime_hours'], 21)
    def _fee_velocity_policy(self, sustained_ticks=2, ratio=3.0):
        return {'enabled_conditions':['fee_velocity_change'],'cooldown_seconds':3600,'schema_version':1,'fee_velocity_growth_ratio':ratio,'fee_velocity_sustained_ticks':sustained_ticks}
    def _fee_velocity_packet(self, level, change_pct):
        pkt=self.make_packet()
        pkt['sources']={'market_data':{'ok':True,'data':{}},'jupiter':{'ok':True,'data':{}},'meteora':{'ok':True,'data':[]},'rpc_wallet_public':{'ok':True,'data':{}}}
        pkt['derived']['fee_generation']={'fee_velocity_usd_per_hour':level,'fee_velocity_change_pct':change_pct}
        pkt['derived']['price_source_disagreement_bps']=0
        return pkt
    def _fee_velocity_eval(self, pkt, policy, now):
        with mock.patch.object(mw, 'now_ms', return_value=now):
            return mw.evaluate(pkt, policy, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
    def test_fee_velocity_spike_step_and_decay_clears_without_reason(self):
        policy=self._fee_velocity_policy(); now=1_700_000_000_000
        first=self._fee_velocity_eval(self._fee_velocity_packet(2700.0, 2600.0), policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        self.assertFalse(any(r.get('code')=='fee_velocity_change' for r in first['reasons']))
        second=self._fee_velocity_eval(self._fee_velocity_packet(100.0, -96.0), policy, now+300000)
        self.assertFalse(any(r.get('code')=='fee_velocity_change' for r in second['reasons']))
        st=second.get('_wake_condition_state') or {}
        self.assertNotIn('fee_velocity_spike_since_ms', st)
    def test_fee_velocity_spike_step_and_hold_emits_sustained_reason(self):
        policy=self._fee_velocity_policy(); now=1_700_000_000_000
        first=self._fee_velocity_eval(self._fee_velocity_packet(400.0, 300.0), policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        self.assertFalse(any(r.get('code')=='fee_velocity_change' for r in first['reasons']))
        second=self._fee_velocity_eval(self._fee_velocity_packet(400.0, 0.0), policy, now+300000)
        reasons=[r for r in second['reasons'] if r.get('code')=='fee_velocity_change']
        self.assertEqual(len(reasons), 1)
        reason=reasons[0]
        self.assertTrue(reason.get('sustained'))
        self.assertAlmostEqual(reason['spike_baseline'], 100.0)
        self.assertEqual(reason['fee_velocity_change_pct'], 0.0)
    def test_fee_velocity_spike_emit_clears_transient_state(self):
        policy=self._fee_velocity_policy(); now=1_700_000_000_000
        limits={'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}
        pkt1=self._fee_velocity_packet(400.0, 300.0); pkt1['ts_ms']=now
        pkt2=self._fee_velocity_packet(400.0, 0.0); pkt2['ts_ms']=now+300000
        with mock.patch.object(mw, 'now_ms', return_value=now):
            first=mw.evaluate(pkt1, policy, limits, apply_cd=False, external_state=False)
        self.assertFalse(any(r.get('code')=='fee_velocity_change' for r in first['reasons']))
        self.assertIn('fee_velocity_spike_since_ms', policy.get('_transient_wake_condition_state', {}))
        with mock.patch.object(mw, 'now_ms', return_value=now+300000):
            second=mw.evaluate(pkt2, policy, limits, apply_cd=False, external_state=False)
        reasons=[r for r in second['reasons'] if r.get('code')=='fee_velocity_change']
        self.assertEqual(len(reasons), 1)
        self.assertTrue(reasons[0].get('sustained'))
        st=policy.get('_transient_wake_condition_state') or {}
        self.assertNotIn('fee_velocity_spike_since_ms', st)
    def test_fee_velocity_spike_oscillation_guard_negative_change_no_reason(self):
        policy=self._fee_velocity_policy(); now=1_700_000_000_000
        first=self._fee_velocity_eval(self._fee_velocity_packet(2700.0, 2600.0), policy, now)
        mw.persist_wake_condition_state(first.pop('_wake_condition_state', None))
        second=self._fee_velocity_eval(self._fee_velocity_packet(150.0, -96.0), policy, now+300000)
        self.assertFalse(any(r.get('code')=='fee_velocity_change' for r in second['reasons']))
    def test_fee_velocity_sustained_ticks_one_legacy_immediate(self):
        policy=self._fee_velocity_policy(sustained_ticks=1); now=1_700_000_000_000
        ev=self._fee_velocity_eval(self._fee_velocity_packet(400.0, 300.0), policy, now)
        reasons=[r for r in ev['reasons'] if r.get('code')=='fee_velocity_change']
        self.assertEqual(len(reasons), 1)
        self.assertNotIn('sustained', reasons[0])
    def _inventory_policy(self):
        return {'enabled_conditions':['inventory_below_band'],'inventory_min_hype_share_pct':70,'inventory_min_equity_usd':200,'inventory_review_interval_seconds':21600,'cooldown_seconds':0,'schema_version':1}
    def _inventory_packet(self, hype_share_pct=60.0, equity_usd=1000.0):
        pkt=self.make_packet()
        pkt['sources']={'market_data':{'ok':True,'data':{}},'jupiter':{'ok':True,'data':{}},'meteora':{'ok':True,'data':[]},'rpc_wallet_public':{'ok':True,'data':{}}}
        pkt['derived']['price_source_disagreement_bps']=0
        pkt['derived']['pair_errors']=[]
        pkt['derived']['hype_price_usd']=10.0
        hype_usd=equity_usd*hype_share_pct/100.0
        pkt['derived']['inventory']={'hype_exposure_usd':hype_usd,'usdc_exposure_usd':equity_usd-hype_usd,'hype_share_pct':hype_share_pct,'inventory_gap_pct':100-hype_share_pct}
        return pkt
    def _write_inventory_posture(self, **overrides):
        rec={'reason':'temporary underweight','review_at_ms':1_700_000_000_000+3600000,'target_hype_share_pct':60}
        rec.update(overrides)
        (mw.ROOT/'state/inventory_posture.json').write_text(json.dumps(rec))
    def _inventory_eval(self, pkt, now=1_700_000_000_000):
        with mock.patch.object(mw, 'now_ms', return_value=now):
            return mw.evaluate(pkt, self._inventory_policy(), {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
    def test_inventory_below_band_missing_record_wakes(self):
        ev=self._inventory_eval(self._inventory_packet())
        reasons=[r for r in ev['reasons'] if r.get('code')=='inventory_below_band']
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]['record_status'], 'missing')
        self.assertEqual(reasons[0]['severity'], 'medium')
        self.assertEqual(reasons[0]['interval_seconds'], 21600)
    def test_inventory_below_band_valid_record_silences(self):
        self._write_inventory_posture()
        ev=self._inventory_eval(self._inventory_packet())
        self.assertFalse(any(r.get('code')=='inventory_below_band' for r in ev['reasons']))
    def test_inventory_below_band_expired_record_wakes(self):
        self._write_inventory_posture(review_at_ms=1_700_000_000_000-1)
        ev=self._inventory_eval(self._inventory_packet())
        reasons=[r for r in ev['reasons'] if r.get('code')=='inventory_below_band']
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]['record_status'], 'expired')
    def test_inventory_below_band_falsified_record_wakes(self):
        (mw.ROOT/'research').mkdir()
        (mw.ROOT/'research/market_trends.json').write_text(json.dumps({'horizons':{'6h':{'price_return_pct':1.5}}}))
        self._write_inventory_posture(invalidation={'metric':'hype_price_usd','op':'>','value':9.0})
        ev=self._inventory_eval(self._inventory_packet())
        reasons=[r for r in ev['reasons'] if r.get('code')=='inventory_below_band']
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]['record_status'], 'falsified')
    def test_inventory_above_band_silent_regardless_of_record(self):
        self._write_inventory_posture(review_at_ms=1_700_000_000_000-1)
        ev=self._inventory_eval(self._inventory_packet(hype_share_pct=70.0))
        self.assertFalse(any(r.get('code')=='inventory_below_band' for r in ev['reasons']))
    def test_inventory_below_min_equity_silent(self):
        ev=self._inventory_eval(self._inventory_packet(hype_share_pct=60.0, equity_usd=199.99))
        self.assertFalse(any(r.get('code')=='inventory_below_band' for r in ev['reasons']))
    def _write_market_trends(self, ret_24h_pct=5.0):
        (mw.ROOT/'research').mkdir(exist_ok=True)
        (mw.ROOT/'research/market_trends.json').write_text(json.dumps({'horizons':{'24h':{'price_return_pct':ret_24h_pct}}}))
    def test_inventory_alpha_in_compact_context_when_underweight(self):
        self._write_market_trends(5.0)
        pkt=self._inventory_packet(hype_share_pct=60.0, equity_usd=1000.0)
        pkt['derived']['positions']=[{'position':'P1','pool':'POOL','position_fee_velocity_usd_per_hour':0.5}]
        ev=self._inventory_eval(pkt)
        alpha=ev['compact_context']['inventory_alpha']
        self.assertEqual(alpha['hype_share_pct'], 60.0)
        self.assertEqual(alpha['inventory_gap_pct'], 40.0)
        self.assertEqual(alpha['ret_24h_pct'], 5.0)
        self.assertEqual(alpha['underweight_alpha_drag_if_24h_return_repeats_usd'], 20.0)
        self.assertEqual(alpha['fee_offset_24h_usd'], 12.0)
    def test_inventory_below_band_wake_includes_alpha_fields(self):
        self._write_market_trends(8.0)
        ev=self._inventory_eval(self._inventory_packet())
        reasons=[r for r in ev['reasons'] if r.get('code')=='inventory_below_band']
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]['ret_24h_pct'], 8.0)
        self.assertEqual(reasons[0]['underweight_alpha_drag_if_24h_return_repeats_usd'], 32.0)
        self.assertEqual(reasons[0]['fee_offset_24h_usd'], 0.0)
    def test_inventory_valid_posture_silences_wake_but_alpha_stays_in_context(self):
        self._write_market_trends(10.0)
        self._write_inventory_posture()
        ev=self._inventory_eval(self._inventory_packet())
        self.assertFalse(any(r.get('code')=='inventory_below_band' for r in ev['reasons']))
        alpha=ev['compact_context']['inventory_alpha']
        self.assertEqual(alpha['ret_24h_pct'], 10.0)
        self.assertEqual(alpha['underweight_alpha_drag_if_24h_return_repeats_usd'], 40.0)
    def test_inventory_alpha_null_ret_when_trends_missing(self):
        ev=self._inventory_eval(self._inventory_packet())
        alpha=ev['compact_context']['inventory_alpha']
        self.assertIsNone(alpha['ret_24h_pct'])
        self.assertIsNone(alpha['underweight_alpha_drag_if_24h_return_repeats_usd'])
        reasons=[r for r in ev['reasons'] if r.get('code')=='inventory_below_band']
        self.assertIsNone(reasons[0]['ret_24h_pct'])
    def test_inventory_alpha_zero_drag_on_negative_return(self):
        self._write_market_trends(-6.0)
        ev=self._inventory_eval(self._inventory_packet())
        alpha=ev['compact_context']['inventory_alpha']
        self.assertEqual(alpha['ret_24h_pct'], -6.0)
        self.assertEqual(alpha['underweight_alpha_drag_if_24h_return_repeats_usd'], 0.0)
    def test_idle_wallet_capital_removed(self):
        self.assertNotIn('idle_wallet_capital', mw.IMPLEMENTED_CONDITIONS)
        with self.assertRaisesRegex(ValueError, 'unknown enabled conditions'):
            mw.validate_policy({'enabled_conditions':['idle_wallet_capital'],'cooldown_seconds':0,'schema_version':1})
        ev=mw.evaluate(self._review_packet(), {'enabled_conditions':['idle_wallet_capital'],'cooldown_seconds':0,'schema_version':1}, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertFalse(any(r.get('code')=='idle_wallet_capital' for r in ev['reasons']))
    def _claim_fees_packet(self, positions=None):
        pkt=self.make_packet()
        pkt['sources']={'market_data':{'ok':True,'data':{}},'jupiter':{'ok':True,'data':{}},'meteora':{'ok':True,'data':[]},'rpc_wallet_public':{'ok':True,'data':{}}}
        pkt['derived']['positions']=positions if positions is not None else [{'position':'P1','pool':'POOL','in_range':True,'claimable_fee_usd':3.0}]
        pkt['derived']['price_source_disagreement_bps']=0
        return pkt
    def test_claim_fees_due_wakes_at_threshold(self):
        pol={'enabled_conditions':['claim_fees_due'],'claim_min_claimable_usd':3.0,'claim_review_interval_seconds':21600,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(self._claim_fees_packet(), pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['reasons'][0]['code'],'claim_fees_due')
        self.assertEqual(ev['reasons'][0]['claimable_usd'],3.0)
        self.assertEqual(ev['reasons'][0]['interval_seconds'],21600)
    def test_claim_fees_due_silent_when_flat(self):
        pol={'enabled_conditions':['claim_fees_due'],'claim_min_claimable_usd':3.0,'claim_review_interval_seconds':21600,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(self._claim_fees_packet(positions=[]), pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertFalse(any(r.get('code')=='claim_fees_due' for r in ev['reasons']))
    def test_claim_fees_due_silent_below_threshold(self):
        pol={'enabled_conditions':['claim_fees_due'],'claim_min_claimable_usd':3.0,'claim_review_interval_seconds':21600,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(self._claim_fees_packet(positions=[{'position':'P1','pool':'POOL','in_range':True,'claimable_fee_usd':2.99}]), pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertFalse(any(r.get('code')=='claim_fees_due' for r in ev['reasons']))
    def test_claim_fees_due_silent_when_not_enabled(self):
        pol={'enabled_conditions':[],'claim_min_claimable_usd':3.0,'claim_review_interval_seconds':21600,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(self._claim_fees_packet(), pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertFalse(any(r.get('code')=='claim_fees_due' for r in ev['reasons']))
    def test_replay_and_live_cooldown_sequences_match(self):
        rows=[]
        for ts in (1_000_000,1_300_000,1_600_000):
            rows.append({'packet':{'ts_ms':ts,'sources':{'market_data':{'ok':True}},'derived':{'market':{},'positions':[],'price_source_disagreement_bps':0}}})
        policy={'schema_version':1,'cooldown_seconds':3600,'enabled_conditions':['flat_entry_review'],'flat_entry_review_wakes':True,'flat_entry_review_interval_seconds':300}
        limits={'max_data_age_seconds':180,'max_source_price_disagreement_bps':75}
        state={}; live=[]
        for row in rows:
            pkt=row['packet']
            reasons=mw.raw_reasons(pkt, policy, limits, now=pkt['ts_ms'], external_state=False)
            kept, suppressed, state=mw.apply_cooldown(reasons, policy, pkt['ts_ms'], state)
            live.append(bool(kept))
        result=replay.eval_policy(rows, policy, limits)
        self.assertEqual(live, [True, True, False])
        self.assertEqual(result['wakes'], sum(live))
        self.assertEqual(result['non_wakes'], len(live)-sum(live))
    def _near_edge_policy(self, bps=40, pct=20, legacy_only=False):
        pol={'enabled_conditions':['position_range_risk'],'cooldown_seconds':0,'schema_version':1,'position_near_edge_pct':pct}
        if not legacy_only: pol['position_near_edge_bps']=bps
        return pol
    def _near_edge_packet(self, positions):
        pkt=self.make_packet()
        pkt['derived']['positions']=positions
        return pkt
    def _near_edge_eval(self, positions, policy):
        return mw.evaluate(self._near_edge_packet(positions), policy, {'max_data_age_seconds':180}, apply_cd=False)
    def test_position_near_edge_bps_narrow_three_bins_no_wake(self):
        pos={'position':'P1','pool':'POOL','in_range':True,'edge_pct':30.0,'edge_distance_bps':60}
        ev=self._near_edge_eval([pos], self._near_edge_policy(bps=40))
        self.assertFalse(any(r.get('code')=='position_near_edge' for r in ev['reasons']))
    def test_position_near_edge_bps_narrow_one_bin_wakes(self):
        pos={'position':'P1','pool':'POOL','in_range':True,'edge_pct':10.0,'edge_distance_bps':20}
        ev=self._near_edge_eval([pos], self._near_edge_policy(bps=40))
        reasons=[r for r in ev['reasons'] if r.get('code')=='position_near_edge']
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]['edge_distance_bps'], 20)
        self.assertEqual(reasons[0]['edge_pct'], 10.0)
    def test_position_near_edge_bps_wide_one_bin_wakes(self):
        pos={'position':'P1','pool':'POOL','in_range':True,'edge_pct':2.08,'edge_distance_bps':20}
        ev=self._near_edge_eval([pos], self._near_edge_policy(bps=40))
        reasons=[r for r in ev['reasons'] if r.get('code')=='position_near_edge']
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]['edge_distance_bps'], 20)
    def test_position_near_edge_legacy_pct_without_bps_key(self):
        pos={'position':'P1','pool':'POOL','in_range':True,'edge_pct':15.0,'edge_distance_bps':60}
        ev=self._near_edge_eval([pos], self._near_edge_policy(legacy_only=True))
        reasons=[r for r in ev['reasons'] if r.get('code')=='position_near_edge']
        self.assertEqual(len(reasons), 1)
        self.assertEqual(reasons[0]['edge_pct'], 15.0)
    def test_enrich_meteora_edge_distance_bps(self):
        pool={'pool':'POOL','tokenX':{'mint':mw.BASE,'decimals':9},'tokenY':{'mint':mw.QUOTE,'decimals':6},'binStep':20,'activeBin':{'binId':103},'reserves':{'xAmount':{'raw':'1000000000'},'yAmount':{'raw':'1000000'}},'feeInfo':{'baseFeeRatePercentage':'0.2','protocolFeePercentage':'0'},'positions':[{'publicKey':'P1','lowerBinId':100,'upperBinId':110,'totalXAmount':'0','totalYAmount':'0','feeX':'0','feeY':'0'}]}
        _, positions, _, _, _=mw.enrich_meteora({'meteora':{'data':[pool]}}, 10, [], True)
        self.assertEqual(positions[0]['edge_distance_bps'], 60.0)
        self.assertAlmostEqual(positions[0]['edge_pct'], 30.0)
    def test_enrich_meteora_edge_distance_bps_missing_bin_step(self):
        pool={'pool':'POOL','tokenX':{'mint':mw.BASE,'decimals':9},'tokenY':{'mint':mw.QUOTE,'decimals':6},'activeBin':{'binId':103},'reserves':{'xAmount':{'raw':'1000000000'},'yAmount':{'raw':'1000000'}},'feeInfo':{'baseFeeRatePercentage':'0.2','protocolFeePercentage':'0'},'positions':[{'publicKey':'P1','lowerBinId':100,'upperBinId':110,'totalXAmount':'0','totalYAmount':'0','feeX':'0','feeY':'0'}]}
        _, positions, _, _, _=mw.enrich_meteora({'meteora':{'data':[pool]}}, 10, [], True)
        self.assertIsNone(positions[0]['edge_distance_bps'])
        self.assertAlmostEqual(positions[0]['edge_pct'], 30.0)
if __name__=='__main__': unittest.main()
