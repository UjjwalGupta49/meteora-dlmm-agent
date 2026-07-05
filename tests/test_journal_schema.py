import io, json, tempfile, unittest
from pathlib import Path
from unittest import mock
import scripts.journal as journal

class JournalSchemaTests(unittest.TestCase):
    def setUp(self):
        self.old=journal.ROOT; self.td=tempfile.TemporaryDirectory(); journal.ROOT=Path(self.td.name)
    def tearDown(self):
        journal.ROOT=self.old; self.td.cleanup()
    def rows(self, kind='decisions'):
        return [json.loads(line) for line in (journal.ROOT/'logs'/(kind+'.jsonl')).read_text().splitlines()]
    def test_valid_hold_passes(self):
        journal.append('decisions', {'action':'hold','wake_reasons':['x'],'rationale':'r'})
        row=self.rows()[0]
        self.assertEqual(row['schema_version'], 2)
        self.assertEqual(row['action'], 'hold')
    def test_enter_without_strategy_id_fails(self):
        with self.assertRaisesRegex(ValueError, 'strategy_id'):
            journal.append('decisions', {'action':'enter','wake_reasons':['x'],'rationale':'r','side':'two_sided','bin_radius':10,'pool':'P','prediction':'p','invalidation_trigger':'i'})
        self.assertFalse((journal.ROOT/'logs/decisions.jsonl').exists())
    def test_enter_with_full_attribution_passes(self):
        journal.append('decisions', {'action':'enter','wake_reasons':['x'],'rationale':['r'],'strategy_id':'s','side':'two_sided','bin_radius':10,'pool':'P','prediction':'p','invalidation_trigger':'i','prediction_check':{'metric':'m','op':'>=','value':1.5,'horizon_hours':2}})
        self.assertEqual(self.rows()[0]['strategy_id'], 's')
    def test_bad_prediction_check_shape_fails(self):
        with self.assertRaisesRegex(ValueError, 'prediction_check'):
            journal.append('decisions', {'action':'enter','wake_reasons':['x'],'rationale':'r','strategy_id':'s','side':'two_sided','bin_radius':10,'pool':'P','prediction':'p','invalidation_trigger':'i','prediction_check':{'metric':'m','op':'>=','value':1}})
        self.assertFalse((journal.ROOT/'logs/decisions.jsonl').exists())
    def test_duplicate_prediction_for_different_position_fails(self):
        (journal.ROOT/'state').mkdir()
        (journal.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'prediction': 'same forecast'}}))
        with self.assertRaisesRegex(ValueError, 'duplicate_prediction'):
            journal.append('decisions', {'action':'enter','position':'POS2','wake_reasons':['x'],'rationale':'r','strategy_id':'s','side':'two_sided','bin_radius':10,'pool':'P','prediction':'same forecast','invalidation_trigger':'i'})
        self.assertFalse((journal.ROOT/'logs/decisions.jsonl').exists())
    def test_duplicate_prediction_for_same_position_passes(self):
        (journal.ROOT/'state').mkdir()
        (journal.ROOT/'state/invalidation_registry.json').write_text(json.dumps({'POS1': {'prediction': 'same forecast'}}))
        journal.append('decisions', {'action':'enter','position':'POS1','wake_reasons':['x'],'rationale':'r','strategy_id':'s','side':'two_sided','bin_radius':10,'pool':'P','prediction':'same forecast','invalidation_trigger':'i'})
        self.assertEqual(self.rows()[0]['position'], 'POS1')
    def test_duplicate_prediction_missing_registry_passes(self):
        journal.append('decisions', {'action':'enter','position':'POS2','wake_reasons':['x'],'rationale':'r','strategy_id':'s','side':'two_sided','bin_radius':10,'pool':'P','prediction':'same forecast','invalidation_trigger':'i'})
        self.assertEqual(self.rows()[0]['position'], 'POS2')
    def test_executions_kind_is_not_validated(self):
        journal.append('executions', {'action':'enter'})
        self.assertEqual(self.rows('executions')[0]['action'], 'enter')
    def test_inventory_posture_cli_valid_writes_state_file(self):
        payload={'reason':'underweight until momentum fades','review_at_ms':1_000_000+3600000,'target_hype_share_pct':60,'invalidation':{'metric':'hype_price_usd','op':'>','value':10}}
        with mock.patch.object(journal.time, 'time', return_value=1000.0), mock.patch('sys.argv', ['journal.py','inventory_posture','--json',json.dumps(payload)]), mock.patch('sys.stdout', io.StringIO()):
            self.assertEqual(journal.main(), 0)
        row=json.loads((journal.ROOT/'state/inventory_posture.json').read_text())
        self.assertEqual(row['author'], 'meteoratrader')
        self.assertEqual(row['written_at_ms'], 1_000_000)
        self.assertEqual(row['reason'], payload['reason'])
    def test_inventory_posture_missing_reason_rejected_without_write(self):
        with mock.patch.object(journal.time, 'time', return_value=1000.0):
            with self.assertRaisesRegex(ValueError, 'reason'):
                journal.append('inventory_posture', {'review_at_ms':1_000_000+3600000,'target_hype_share_pct':60})
        self.assertFalse((journal.ROOT/'state/inventory_posture.json').exists())
    def test_inventory_posture_past_review_rejected_without_write(self):
        with mock.patch.object(journal.time, 'time', return_value=1000.0):
            with self.assertRaisesRegex(ValueError, 'review_at_ms_not_future'):
                journal.append('inventory_posture', {'reason':'stale','review_at_ms':999_999,'target_hype_share_pct':60})
        self.assertFalse((journal.ROOT/'state/inventory_posture.json').exists())

if __name__=='__main__': unittest.main()
