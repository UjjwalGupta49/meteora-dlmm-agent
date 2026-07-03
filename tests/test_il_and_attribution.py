"""Tests: IL calculator math, executor attribution enforcement, ledger
field-presence handling."""
import unittest

import scripts.il_calculator as il
import scripts.execution as ex


class ILCalculatorTests(unittest.TestCase):
    def test_il_fraction_known_values(self):
        self.assertAlmostEqual(il.il_fraction(1.0), 0.0)
        # 2x price move on full-range 50/50 AMM: IL ~ -5.72%
        self.assertAlmostEqual(il.il_fraction(2.0), -0.0572, places=3)
        self.assertAlmostEqual(il.il_fraction(0.5), -0.0572, places=3)

    def test_il_rejects_nonpositive_ratio(self):
        with self.assertRaises(ValueError):
            il.il_fraction(0)

    def test_claim_verdicts(self):
        ns = type('A', (), {'claimable_usd': 37.67, 'gas_sol': 0.0002, 'sol_price': 150.0, 'multiple': 5.0})
        self.assertEqual(il.cmd_claim(ns)['verdict'], 'claim')
        ns.claimable_usd = 0.05
        self.assertEqual(il.cmd_claim(ns)['verdict'], 'wait')

    def test_claim_measured_cost_overrides_gas_inputs(self):
        ns = type('A', (), {'claimable_usd': 1.0, 'gas_sol': 0.0002, 'sol_price': 150.0, 'multiple': 5.0,
                            'measured_cost_usd': 0.1})
        out = il.cmd_claim(ns)
        self.assertEqual(out['gas_usd'], 0.1)
        self.assertEqual(out['threshold_usd'], 0.5)

    def test_rebalance_verdicts(self):
        ns = type('A', (), {'position_value': 250.0, 'expected_fee_velocity': 0.5, 'expected_active_hours': 12,
                            'gas_sol': 0.0002, 'sol_price': 150.0, 'tx_count': 2, 'slippage_bps': 10})
        out = il.cmd_rebalance(ns)
        self.assertEqual(out['verdict'], 'recommend')  # $6 fees vs ~$0.31 cost
        ns.expected_fee_velocity = 0.01
        self.assertEqual(il.cmd_rebalance(ns)['verdict'], 'skip')

    def test_rebalance_measured_cost_overrides_gas_inputs(self):
        ns = type('A', (), {'position_value': 250.0, 'expected_fee_velocity': 1.0, 'expected_active_hours': 1,
                            'gas_sol': 0.0002, 'sol_price': 150.0, 'tx_count': 2, 'slippage_bps': 10,
                            'measured_cost_usd': 0.2})
        out = il.cmd_rebalance(ns)
        self.assertEqual(out['cost_breakdown']['gas_usd'], 0.2)
        self.assertEqual(out['cost_usd'], 0.45)


class AttributionTests(unittest.TestCase):
    def test_live_entry_without_attribution_raises(self):
        with self.assertRaises(RuntimeError) as ctx:
            ex.require_entry_attribution('', '', submit=True)
        self.assertIn('live_entry_requires_attribution', str(ctx.exception))

    def test_live_entry_with_attribution_passes(self):
        out = ex.require_entry_attribution('two_sided_spot_lp',
                                           'position fee velocity >= $0.5/h within 6h else close review',
                                           submit=True)
        self.assertEqual(out, {})

    def test_short_prediction_rejected_live(self):
        with self.assertRaises(RuntimeError):
            ex.require_entry_attribution('momentum_fee_lp', 'fees good', submit=True)

    def test_dry_run_only_warns(self):
        out = ex.require_entry_attribution('', '', submit=False)
        self.assertIn('attribution_warning', out)


if __name__ == '__main__':
    unittest.main()
