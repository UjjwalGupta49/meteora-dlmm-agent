import unittest, tempfile, json, time, os
from unittest import mock
from pathlib import Path
import scripts.execution as ex
class ExecutionLimitTests(unittest.TestCase):
    def setUp(self):
        self.old=ex.ROOT; self.old_pub=os.environ.get('SOLANA_PUBLIC_KEY'); os.environ['SOLANA_PUBLIC_KEY']='PUB'; self.td=tempfile.TemporaryDirectory(); ex.ROOT=Path(self.td.name)
        (ex.ROOT/'config').mkdir(); (ex.ROOT/'state').mkdir(); (ex.ROOT/'logs').mkdir()
        (ex.ROOT/'config/trading_limits.json').write_text(json.dumps({'max_usd_per_position':250,'emergency_stop_path':'state/emergency_stop','max_data_age_seconds':180,'max_source_price_disagreement_bps':75,'min_sol_fee_reserve':0}))
        pkt={'ts_ms':int(time.time()*1000),'derived':{'price_source_disagreement_bps':0,'pair_errors':[],'wallet':{'sol_balance':1},'pools':[{'pool':'P','pair_ok':True,'tokenX':{'mint':ex.SOL,'decimals':9},'tokenY':{'mint':ex.USDC,'decimals':6}}]}}
        (ex.ROOT/'state/latest_market_packet.json').write_text(json.dumps(pkt))
        (ex.ROOT/'state/open_positions.json').write_text('[]'); (ex.ROOT/'state/pending_transactions.json').write_text('[]'); (ex.ROOT/'state/position_sync_status.json').write_text('{"status":"synced"}')
    def tearDown(self):
        ex.ROOT=self.old; self.td.cleanup()
        if self.old_pub is None: os.environ.pop('SOLANA_PUBLIC_KEY',None)
        else: os.environ['SOLANA_PUBLIC_KEY']=self.old_pub
    def test_rejects_oversize(self):
        with self.assertRaisesRegex(RuntimeError, 'max_usd'): ex.check_common('enter', 251)
    def test_allows_additional_position_when_no_portfolio_cap_configured(self):
        (ex.ROOT/'state/open_positions.json').write_text('[{"value_usd":240}]')
        ex.check_common('enter', 20, exposure_increase=True)

    def test_rejects_additional_position_over_explicit_portfolio_cap(self):
        limits = json.loads((ex.ROOT/'config/trading_limits.json').read_text())
        limits['max_total_exposure_usd'] = 250
        (ex.ROOT/'config/trading_limits.json').write_text(json.dumps(limits))
        (ex.ROOT/'state/open_positions.json').write_text('[{"value_usd":240}]')
        with self.assertRaisesRegex(RuntimeError, 'max_total_exposure'):
            ex.check_common('enter', 20, exposure_increase=True)

    def test_position_count_limit_is_not_required(self):
        (ex.ROOT/'config/trading_limits.json').write_text(json.dumps({"max_usd_per_position":250,"emergency_stop_path":"state/emergency_stop","max_data_age_seconds":180,"max_source_price_disagreement_bps":75,"min_sol_fee_reserve":0}))
        ex.check_common('enter', 20, exposure_increase=True)
    def test_rejects_duplicate_pending(self):
        (ex.ROOT/'state/pending_transactions.json').write_text('[{"status":"built","action":"swap","pool":"P"}]')
        with self.assertRaisesRegex(RuntimeError, 'duplicate'): ex.check_common('swap', 1, pool='P')
    def test_emergency_stop(self):
        (ex.ROOT/'state/emergency_stop').write_text('stop')
        with self.assertRaisesRegex(RuntimeError, 'emergency'): ex.check_common('hold', 0)
    def test_missing_required_trading_limit_fails_closed_before_policy_use(self):
        (ex.ROOT/'config/trading_limits.json').write_text(json.dumps({'unused_limit':1}))
        with self.assertRaisesRegex(RuntimeError, 'malformed_trading_limits'):
            ex.check_common('enter', 100)
    def test_invalid_trading_limit_type_fails_closed_before_policy_use(self):
        (ex.ROOT/'config/trading_limits.json').write_text(json.dumps({'max_usd_per_position':'250','emergency_stop_path':'state/emergency_stop','max_data_age_seconds':180,'max_source_price_disagreement_bps':75,'min_sol_fee_reserve':0}))
        with self.assertRaisesRegex(RuntimeError, 'malformed_trading_limits'):
            ex.check_common('enter', 100)
    def test_close_claim_warn_when_position_sync_not_synced(self):
        (ex.ROOT/'state/open_positions.json').write_text('[{"pool":"P","position":"POS","value_usd":10}]')
        (ex.ROOT/'state/position_sync_status.json').write_text('{"status":"unknown_block_exposure_increase","reason":"meteora_read_failed"}')
        warning = ex.position_sync_warning_for_decrease()
        self.assertEqual(warning['code'], 'position_sync_status_not_synced')
        self.assertIn('emergency close', warning['message'])
    def test_close_claim_warn_when_position_sync_missing(self):
        (ex.ROOT/'state/position_sync_status.json').unlink()
        warning = ex.position_sync_warning_for_decrease()
        self.assertEqual(warning['code'], 'position_sync_status_not_synced')
        self.assertEqual(warning['status'], 'missing')
        self.assertIn('emergency close', warning['message'])
    def test_close_claim_warn_when_position_sync_malformed(self):
        (ex.ROOT/'state/position_sync_status.json').write_text('not-json')
        warning = ex.position_sync_warning_for_decrease()
        self.assertEqual(warning['code'], 'position_sync_status_not_synced')
        self.assertEqual(warning['status'], 'malformed')
        self.assertIn('emergency close', warning['message'])
    def test_execute_with_intent_appends_position_sync_warning_without_live_helper(self):
        warning = {'code':'position_sync_status_not_synced','message':'warn only'}
        payload = {'intentId': None, 'positionSyncWarning': warning}
        helper_result = {'ok': True, 'action': 'close', 'submitted': False, 'confirmed': False}
        with mock.patch.object(ex, 'run_helper', return_value=helper_result), mock.patch.object(ex, 'record_result') as record:
            result = ex.execute_with_intent('dlmm', 'close', payload, None)
        self.assertEqual(result['warnings'], [warning])
        record.assert_called_once_with('close', result, payload)
    def test_invalidation_registry_created_on_confirmed_enter(self):
        payload = {
            'intentId': 'intent-enter-1',
            'pool': 'P',
            'strategyId': 'two_sided_spot_lp',
            'prediction': 'position fee velocity >= $0.5/h within 6h else close',
            'invalidationTrigger': 'economically_out_of_range for more than 2 hours',
        }
        helper_result = {'ok': True, 'action': 'enter', 'submitted': True, 'confirmed': True, 'newPosition': 'NEWPOS'}
        pending_row = {
            'idempotency_key': 'intent-enter-1',
            'action': 'enter',
            'pool': 'P',
            'status': 'confirmed',
            'new_position': 'NEWPOS',
            'intent': payload,
        }
        with mock.patch.object(ex, 'run_helper', return_value=helper_result), mock.patch.object(ex, 'record_result'), mock.patch.object(ex, 'archive_terminal_intent'), mock.patch.object(ex, 'pending', return_value=[pending_row]):
            ex.execute_with_intent('dlmm', 'enter', payload, 'intent-enter-1')
        reg = ex.load_invalidation_registry()
        self.assertIn('NEWPOS', reg)
        self.assertEqual(reg['NEWPOS']['pool'], 'P')
        self.assertEqual(reg['NEWPOS']['strategy_id'], 'two_sided_spot_lp')
        self.assertEqual(reg['NEWPOS']['invalidation_trigger'], 'economically_out_of_range for more than 2 hours')
    def test_invalidation_registry_removed_on_confirmed_close(self):
        ex.save_invalidation_registry({'OLDPOS': {'pool': 'P', 'strategy_id': 's', 'prediction': 'p', 'invalidation_trigger': 't', 'max_econ_oor_hours': 2.0}})
        payload = {'intentId': 'intent-close-1', 'pool': 'P', 'position': 'OLDPOS'}
        helper_result = {'ok': True, 'action': 'close', 'submitted': True, 'confirmed': True}
        pending_row = {
            'idempotency_key': 'intent-close-1',
            'action': 'close',
            'pool': 'P',
            'position': 'OLDPOS',
            'status': 'confirmed',
            'intent': payload,
        }
        with mock.patch.object(ex, 'run_helper', return_value=helper_result), mock.patch.object(ex, 'record_result'), mock.patch.object(ex, 'archive_terminal_intent'), mock.patch.object(ex, 'pending', return_value=[pending_row]):
            ex.execute_with_intent('dlmm', 'close', payload, 'intent-close-1')
        self.assertNotIn('OLDPOS', ex.load_invalidation_registry())
if __name__=='__main__': unittest.main()
