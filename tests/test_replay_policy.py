import unittest, tempfile, json, subprocess, sys
from pathlib import Path
from scripts import market_watch as mw

class ReplayPolicyTests(unittest.TestCase):
    def test_proposed_policy_changes_results(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            hist=root/'hist.jsonl'; cur=root/'cur.json'; prop=root/'prop.json'
            pkt={'packet': {'ts_ms':1,'sources':{'binance':{'ok':True}},'derived':{'market':{'price_returns_bps':{'5m':100,'15m':0},'volume_growth_ratio':0,'volume_usd_5m':0},'price_source_disagreement_bps':0,'positions':[]}}}
            hist.write_text(json.dumps(pkt)+'\n')
            base={'schema_version':1,'cooldown_seconds':0,'enabled_conditions':[]}
            proposed={'schema_version':1,'cooldown_seconds':0,'enabled_conditions':['material_price_move'],'material_price_move_bps_5m':60}
            cur.write_text(json.dumps(base)); prop.write_text(json.dumps(proposed))
            project=Path(__file__).resolve().parents[1]
            cp=subprocess.run([sys.executable,'scripts/replay_wake_policy.py','--history',str(hist),'--current-policy',str(cur),'--proposed-policy',str(prop)], cwd=project, text=True, capture_output=True, timeout=30)
            self.assertEqual(cp.returncode,0,cp.stderr+cp.stdout)
            out=json.loads(cp.stdout)
            self.assertEqual(out['current_policy_result']['wakes'],0)
            self.assertEqual(out['proposed_policy_result']['wakes'],1)
    def test_replay_models_stable_cooldown(self):
        rows=[]
        # Same magnitude tier on both snapshots (both < 3x threshold): the repeat
        # must be cooled. Tier escalation breaking through is covered by
        # tests/test_wake_escalation.py.
        for ts,bps in [(1_000_000,100),(1_300_000,110)]:
            rows.append({'packet':{'ts_ms':ts,'sources':{},'derived':{'market':{'price_returns_bps':{'5m':bps},'volume_growth_ratio':0,'volume_usd_5m':0},'positions':[]}}})
        policy={'schema_version':1,'cooldown_seconds':1800,'enabled_conditions':['material_price_move'],'material_price_move_bps_5m':60}
        result=__import__('scripts.replay_wake_policy',fromlist=['eval_policy']).eval_policy(rows,policy,{'max_data_age_seconds':180})
        self.assertEqual(result['wakes'],1)
        self.assertEqual(result['non_wakes'],1)

    def test_denominator_counts_only_valid_snapshots(self):
        replay=__import__('scripts.replay_wake_policy',fromlist=['eval_policy'])
        rows=[
            {'packet':{'ts_ms':1_000,'sources':{},'derived':{'market':{'price_returns_bps':{'5m':100}},'positions':[]}}},
            {'packet':{'ts_ms':0,'sources':{},'derived':{}}},
            {'packet':{'ts_ms':'bad','sources':{},'derived':{}}},
        ]
        policy={'schema_version':1,'cooldown_seconds':0,'enabled_conditions':['material_price_move'],'material_price_move_bps_5m':60}
        result=replay.eval_policy(rows,policy,{'max_data_age_seconds':180})
        self.assertEqual(result['snapshots'],1)
        self.assertEqual(result['malformed'],2)
        self.assertEqual(result['wakes'],1)

    def test_invalid_policy_rejected(self):
        replay=__import__('scripts.replay_wake_policy',fromlist=['eval_policy'])
        with self.assertRaises(ValueError):
            replay.eval_policy([], {'schema_version':1,'cooldown_seconds':0,'enabled_conditions':['nope']}, {})

    def test_cli_rejects_invalid_current_policy(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); hist=root/'hist.jsonl'; cur=root/'cur.json'
            hist.write_text('')
            cur.write_text(json.dumps({'schema_version':1,'cooldown_seconds':0,'enabled_conditions':['nope']}))
            project=Path(__file__).resolve().parents[1]
            cp=subprocess.run([sys.executable,'scripts/replay_wake_policy.py','--history',str(hist),'--current-policy',str(cur)], cwd=project, text=True, capture_output=True, timeout=30)
            self.assertNotEqual(cp.returncode,0)
    def test_replay_ignores_live_pending_emergency_and_cooldown_state(self):
        replay=__import__('scripts.replay_wake_policy',fromlist=['eval_policy'])
        with tempfile.TemporaryDirectory() as td:
            old_root=mw.ROOT
            mw.ROOT=Path(td)
            try:
                (mw.ROOT/'state').mkdir()
                (mw.ROOT/'state/emergency_stop').write_text('stop')
                (mw.ROOT/'state/pending_transactions.json').write_text(json.dumps([{'idempotency_key':'P','status':'unknown'}]))
                (mw.ROOT/'state/wake_cooldowns.json').write_text(json.dumps({'anything':9999999999999}))
                rows=[{'packet':{'ts_ms':1_000_000,'sources':{},'derived':{'market':{},'positions':[]}}}]
                policy={'schema_version':1,'cooldown_seconds':1800,'enabled_conditions':['emergency_stop','pending_transaction'],'pending_tx_wakes':True}
                result=replay.eval_policy(rows,policy,{'max_data_age_seconds':180,'emergency_stop_path':'state/emergency_stop'})
                self.assertEqual(result['snapshots'],1)
                self.assertEqual(result['wakes'],0)
                self.assertEqual(result['reasons'],{})
            finally:
                mw.ROOT=old_root

if __name__=='__main__': unittest.main()
