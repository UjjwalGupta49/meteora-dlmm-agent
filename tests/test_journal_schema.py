import json, tempfile, unittest
from pathlib import Path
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
    def test_executions_kind_is_not_validated(self):
        journal.append('executions', {'action':'enter'})
        self.assertEqual(self.rows('executions')[0]['action'], 'enter')

if __name__=='__main__': unittest.main()
