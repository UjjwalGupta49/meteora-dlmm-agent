import unittest

from scripts.invalidation_enforcer import enforcement_due


NOW = 10_000_000
HOUR_MS = 3_600_000
CFG = {'enabled': True, 'after_multiple': 4}


def registry(since, max_hours=2.0):
    return {'POS': {'pool': 'POOL', 'econ_oor_since_ms': since, 'max_econ_oor_hours': max_hours}}


class InvalidationEnforcerTests(unittest.TestCase):
    def test_due_when_over_threshold_and_no_decision_acted(self):
        since = NOW - 9 * HOUR_MS
        due = enforcement_due(registry(since), [{'position': 'POS', 'pool': 'POOL'}], [], {}, NOW, CFG)
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]['position'], 'POS')
        self.assertEqual(due[0]['pool'], 'POOL')

    def test_not_due_when_disabled_or_missing_config(self):
        since = NOW - 9 * HOUR_MS
        open_positions = [{'position': 'POS', 'pool': 'POOL'}]
        self.assertEqual(enforcement_due(registry(since), open_positions, [], {}, NOW, {}), [])
        self.assertEqual(enforcement_due(registry(since), open_positions, [], {}, NOW, {'enabled': False}), [])

    def test_not_due_without_econ_oor_since_ms(self):
        reg = {'POS': {'pool': 'POOL', 'max_econ_oor_hours': 2.0}}
        due = enforcement_due(reg, [{'position': 'POS', 'pool': 'POOL'}], [], {}, NOW, CFG)
        self.assertEqual(due, [])

    def test_not_due_when_position_closed(self):
        since = NOW - 9 * HOUR_MS
        due = enforcement_due(registry(since), [], [], {}, NOW, CFG)
        self.assertEqual(due, [])

    def test_not_due_when_decision_acted_after_breach(self):
        since = NOW - 9 * HOUR_MS
        decisions = [{'ts_ms': since + 1, 'action': 'rebalance', 'position': 'POS'}]
        due = enforcement_due(registry(since), [{'position': 'POS', 'pool': 'POOL'}], decisions, {}, NOW, CFG)
        self.assertEqual(due, [])

    def test_not_due_when_attempt_already_recorded(self):
        since = NOW - 9 * HOUR_MS
        due = enforcement_due(
            registry(since),
            [{'position': 'POS', 'pool': 'POOL'}],
            [],
            {f'POS:{since}': {'ts_ms': NOW}},
            NOW,
            CFG,
        )
        self.assertEqual(due, [])

    def test_threshold_respects_after_multiple_times_max_hours(self):
        since = NOW - 8 * HOUR_MS
        open_positions = [{'position': 'POS', 'pool': 'POOL'}]
        self.assertEqual(enforcement_due(registry(since, 3.0), open_positions, [], {}, NOW, CFG), [])
        due = enforcement_due(registry(since, 1.5), open_positions, [], {}, NOW, CFG)
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]['threshold'], 6.0)


if __name__ == '__main__':
    unittest.main()
