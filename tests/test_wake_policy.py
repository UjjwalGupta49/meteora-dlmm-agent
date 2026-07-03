
import unittest, tempfile, json, os, shutil
from pathlib import Path
import importlib
import scripts.market_watch as mw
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
    def test_invalid_policy_falls_back(self):
        with tempfile.TemporaryDirectory() as td:
            old=mw.ROOT; mw.ROOT=Path(td)
            (mw.ROOT/'config').mkdir(); (mw.ROOT/'state').mkdir()
            (mw.ROOT/'config/wake_conditions.json').write_text('{"enabled_conditions":"bad"}')
            (mw.ROOT/'state/wake_conditions.last_good.json').write_text(json.dumps({'schema_version':1,'enabled_conditions':[],'cooldown_seconds':0}))
            try:
                pol,err=mw.load_policy(); self.assertEqual(pol['enabled_conditions'], []); self.assertIn('invalid_config_fallback', err)
            finally: mw.ROOT=old
if __name__=='__main__': unittest.main()
