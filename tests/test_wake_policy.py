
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
    def test_material_price_wakes(self):
        ev=mw.evaluate(self.make_packet(), {'enabled_conditions':['material_price_move'], 'material_price_move_bps_5m':60}, {'max_data_age_seconds':180})
        self.assertTrue(ev['wakeAgent'])
    def test_false_without_conditions(self):
        ev=mw.evaluate(self.make_packet(), {'enabled_conditions':[], 'material_price_move_bps_5m':60}, {'max_data_age_seconds':180})
        self.assertFalse(ev['wakeAgent'])
    def test_compact_context_regime_is_none_in_replay_mode(self):
        ev=mw.evaluate(self.make_packet(), {'enabled_conditions':['material_price_move'], 'material_price_move_bps_5m':60}, {'max_data_age_seconds':180}, apply_cd=False, external_state=False)
        self.assertIsNone(ev['compact_context']['regime'])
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
    def test_idle_wallet_capital_wakes_with_positions_and_idle_usdc(self):
        pol={'enabled_conditions':['idle_wallet_capital'],'idle_wallet_min_usd':100,'idle_wallet_review_interval_seconds':3600,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(self._review_packet(), pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertTrue(ev['wakeAgent'])
        self.assertEqual(ev['reasons'][0]['code'],'idle_wallet_capital')
        self.assertEqual(ev['reasons'][0]['wallet_usdc'],150.0)
        self.assertEqual(ev['reasons'][0]['interval_seconds'],3600)
    def test_idle_wallet_capital_silent_when_flat(self):
        pol={'enabled_conditions':['idle_wallet_capital'],'idle_wallet_min_usd':100,'idle_wallet_review_interval_seconds':3600,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(self._review_packet(positions=[]), pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertFalse(any(r.get('code')=='idle_wallet_capital' for r in ev['reasons']))
    def test_idle_wallet_capital_silent_below_threshold(self):
        pol={'enabled_conditions':['idle_wallet_capital'],'idle_wallet_min_usd':100,'idle_wallet_review_interval_seconds':3600,'cooldown_seconds':0,'schema_version':1}
        ev=mw.evaluate(self._review_packet(wallet_usdc=99.99), pol, {'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}, apply_cd=False)
        self.assertFalse(any(r.get('code')=='idle_wallet_capital' for r in ev['reasons']))
    def test_idle_wallet_capital_respects_interval_cooldown(self):
        pol={'enabled_conditions':['idle_wallet_capital'],'idle_wallet_min_usd':100,'idle_wallet_review_interval_seconds':3600,'cooldown_seconds':0,'schema_version':1}
        limits={'max_source_price_disagreement_bps':75,'max_data_age_seconds':180}
        pkt=self._review_packet()
        ev1=mw.evaluate(pkt, pol, limits)
        mw.persist_cooldown_state(ev1.pop('_cooldown_state'))
        ev2=mw.evaluate(pkt, pol, limits)
        self.assertTrue(ev1['wakeAgent'])
        self.assertFalse(ev2['wakeAgent'])
        self.assertEqual(ev2['suppressed_by_cooldown'][0]['code'],'idle_wallet_capital')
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
        self.assertEqual(live, [True, True, True])
        self.assertEqual(result['wakes'], sum(live))
        self.assertEqual(result['non_wakes'], len(live)-sum(live))
if __name__=='__main__': unittest.main()
