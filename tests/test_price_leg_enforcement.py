import json
import tempfile
import unittest
from pathlib import Path

from scripts import execution
from scripts.invalidation_enforcer import (
    FULL_FILL_BELOW_DWELL_MS,
    close_command,
    price_leg_due,
    price_leg_due_from_paths,
)


NOW = 1_000_000_000
CFG = {'enabled': True}


def open_pos(**overrides):
    row = {
        'position': 'POS',
        'pool': 'POOL',
        'value_usd': 120.0,
        'claimable_fee_usd': 2.0,
        'tokenX_ui': 1.0,
        'tokenY_ui': 0.0,
        'activeBinId': 9,
        'lowerBinId': 10,
        'upperBinId': 20,
        'source_ts_ms': NOW,
    }
    row.update(overrides)
    return row


class PriceLegEnforcementTests(unittest.TestCase):
    def test_net_pnl_math_breaches_at_registered_stop_after_confirmation(self):
        reg = {'POS': {'pool': 'POOL', 'net_pnl_stop_pct': -10.0}}
        ledger = [{'position': 'POS', 'entry_value_usd': 150.0, 'fees_observed_usd': 8.0}]
        state = {}
        # first observation stamps the breach but does not fire (glitch protection)
        self.assertEqual(price_leg_due(reg, [open_pos()], ledger, state, NOW, CFG), [])
        # second observation 5 minutes later fires
        later = NOW + 5 * 60 * 1000
        due = price_leg_due(reg, [open_pos(source_ts_ms=later)], ledger, state, later, CFG)
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]['reason'], 'net_pnl_stop')
        self.assertAlmostEqual(due[0]['net_pnl_pct'], -13.3333333333)

        reg['POS']['net_pnl_stop_pct'] = -15.0
        no_breach_state = {}
        self.assertEqual(price_leg_due(reg, [open_pos()], ledger, no_breach_state, NOW, CFG), [])
        self.assertNotIn('net_pnl_breach_since_ms', no_breach_state.get('POS', {}))

    def test_single_glitch_observation_clears_without_firing(self):
        reg = {'POS': {'pool': 'POOL', 'net_pnl_stop_pct': -10.0}}
        ledger = [{'position': 'POS', 'entry_value_usd': 150.0, 'fees_observed_usd': 8.0}]
        state = {}
        self.assertEqual(price_leg_due(reg, [open_pos()], ledger, state, NOW, CFG), [])
        # value recovers on the next observation -> stamp cleared, nothing fires
        later = NOW + 5 * 60 * 1000
        healthy = open_pos(value_usd=160.0, source_ts_ms=later)
        self.assertEqual(price_leg_due(reg, [healthy], ledger, state, later, CFG), [])
        self.assertNotIn('net_pnl_breach_since_ms', state.get('POS', {}))

    def test_absent_registration_never_due(self):
        reg = {'POS': {'pool': 'POOL'}}
        ledger = [{'position': 'POS', 'entry_value_usd': 150.0, 'fees_observed_usd': 8.0}]
        self.assertEqual(price_leg_due(reg, [open_pos()], ledger, {}, NOW, CFG), [])

    def test_missing_ledger_row_not_due_and_notifies(self):
        calls = []
        reg = {'POS': {'pool': 'POOL', 'net_pnl_stop_pct': -10.0}}
        due = price_leg_due(reg, [open_pos()], [], {}, NOW, CFG, notify_fn=lambda *args: calls.append(args))
        self.assertEqual(due, [])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], 'price_leg_unevaluable')
        self.assertEqual(calls[0][3], 6 * 3600)

    def test_stale_value_skips_without_state_mutation(self):
        reg = {
            'POS': {
                'pool': 'POOL',
                'net_pnl_stop_pct': -10.0,
                'close_on_full_fill_below': True,
            }
        }
        ledger = [{'position': 'POS', 'entry_value_usd': 150.0, 'fees_observed_usd': 8.0}]
        state = {}
        due = price_leg_due(
            reg,
            [open_pos(source_ts_ms=NOW - 31 * 60 * 1000)],
            ledger,
            state,
            NOW,
            CFG,
        )
        self.assertEqual(due, [])
        self.assertEqual(state, {})

    def test_full_fill_below_requires_two_observations_and_clears(self):
        reg = {'POS': {'pool': 'POOL', 'close_on_full_fill_below': True}}
        state = {}
        self.assertEqual(price_leg_due(reg, [open_pos()], [], state, NOW, CFG), [])
        self.assertEqual(state, {'POS': {'below_since_ms': NOW}})

        due = price_leg_due(
            reg,
            [open_pos(source_ts_ms=NOW + FULL_FILL_BELOW_DWELL_MS)],
            [],
            state,
            NOW + FULL_FILL_BELOW_DWELL_MS,
            CFG,
        )
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]['reason'], 'full_fill_below')

        self.assertEqual(
            price_leg_due(
                reg,
                [open_pos(activeBinId=12, tokenX_ui=0.5, tokenY_ui=20.0)],
                [],
                state,
                NOW + FULL_FILL_BELOW_DWELL_MS + 1,
                CFG,
            ),
            [],
        )
        self.assertEqual(state, {})  # empty entries are purged

    def test_attempt_dedup_suppresses_same_breach_window(self):
        since = NOW - 1
        reg = {'POS': {'pool': 'POOL', 'net_pnl_stop_pct': -10.0}}
        ledger = [{'position': 'POS', 'entry_value_usd': 150.0, 'fees_observed_usd': 8.0}]
        state = {'POS': {'net_pnl_breach_since_ms': since}}
        attempts = {f'POS:net_pnl_stop:{since}': {'ts_ms': NOW}}
        self.assertEqual(price_leg_due(reg, [open_pos()], ledger, state, NOW, CFG, attempts), [])

    def test_price_leg_close_overrides_min_lifetime(self):
        cmd = close_command({'position': 'POS', 'pool': 'POOL', 'reason': 'net_pnl_stop', 'since_ms': NOW})
        self.assertIn('--override-min-lifetime', cmd)
        self.assertIn('price_leg:net_pnl_stop', cmd)

    def test_unreadable_open_positions_returns_empty_without_raise(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            registry = root / 'registry.json'
            ledger = root / 'ledger.jsonl'
            state = root / 'state.json'
            registry.write_text(json.dumps({'POS': {'pool': 'POOL', 'net_pnl_stop_pct': -10.0}}))
            ledger.write_text(json.dumps({'position': 'POS', 'deployed_usd': 150, 'fees_observed_usd': 8}) + '\n')
            self.assertEqual(
                price_leg_due_from_paths(registry, root / 'missing-open.json', ledger, state, NOW, CFG),
                [],
            )

    def test_unreadable_registry_returns_empty_and_notifies(self):
        calls = []
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            due = price_leg_due_from_paths(
                root / 'missing-registry.json',
                root / 'open.json',
                root / 'ledger.jsonl',
                root / 'state.json',
                NOW,
                CFG,
                notify_fn=lambda *args: calls.append(args),
            )
        self.assertEqual(due, [])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], 'price_leg_unevaluable')

    def test_registry_upsert_is_byte_identical_without_new_args(self):
        original_root = execution.ROOT
        with tempfile.TemporaryDirectory() as td:
            execution.ROOT = Path(td)
            try:
                (execution.ROOT / 'state').mkdir()
                execution.upsert_invalidation_registry('POS', 'POOL', 'sid', 'prediction text')
                data = json.loads((execution.ROOT / 'state/invalidation_registry.json').read_text())
            finally:
                execution.ROOT = original_root
        self.assertEqual(
            sorted(data['POS']),
            ['invalidation_trigger', 'max_econ_oor_hours', 'opened_ms', 'pool', 'prediction', 'strategy_id'],
        )


if __name__ == '__main__':
    unittest.main()
