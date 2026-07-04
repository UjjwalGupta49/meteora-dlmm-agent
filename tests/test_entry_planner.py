import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from sim import entry_planner
from sim.entry_planner import plan, radii_for_range_pcts


HOUR = 3_600_000


def tick(i, price, fee=100.0, tvl=1000.0, active_bin_depth=None):
    out = {
        'ts_ms': i * HOUR,
        'price': price,
        'fee_velocity_usd_per_hour': fee,
        'pool_tvl_usd': tvl,
    }
    if active_bin_depth is not None:
        out['active_bin_depth_usd'] = active_bin_depth
    return out


class EntryPlannerTests(unittest.TestCase):
    def test_radii_for_range_pcts_scales_by_bin_step(self):
        self.assertEqual(radii_for_range_pcts([1.2, 2.4], 20), [6, 12])
        self.assertEqual(radii_for_range_pcts([1.2, 2.4], 10), [12, 24])

    def test_radii_for_range_pcts_deduplicates(self):
        self.assertEqual(radii_for_range_pcts([1.0, 1.04, 2.4], 20), [5, 12])

    def test_sweeps_all_sides_and_sorts_by_net(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        out = plan(ticks, 100.0, [12], 20.0)
        self.assertEqual({r['side'] for r in out['rows']}, {'two_sided', 'one_sided_usdc', 'one_sided_hype'})
        nets = [r['net_usd'] for r in out['rows']]
        self.assertEqual(nets, sorted(nets, reverse=True))
        self.assertGreaterEqual(nets[0], nets[-1])

    def test_rows_include_price_range_pct(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        for radius, bin_step in ((12, 20.0), (24, 10.0)):
            rows = plan(ticks, 100.0, [radius], bin_step)['rows']
            self.assertTrue(rows)
            for row in rows:
                expected_width = 2 * row['radius'] + 1 if row['side'] == 'two_sided' else row['radius']
                self.assertEqual(row['width_bins'], expected_width)
                self.assertEqual(row['price_range_pct'], round(row['radius'] * bin_step / 100.0, 4))

    def test_passes_side_specific_width_bins_to_simulator(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        calls = []

        def fake_sim(*args, **kwargs):
            calls.append((args[3], kwargs.get('width_bins')))
            return {
                'fees_usd': 0.0,
                'exit_value_usd': 100.0,
                'hours_in_range': 0.0,
                'hours_total': 1.0,
                'fee_model_bin_ticks': 0,
                'fee_model_tvl_ticks': 0,
            }

        with patch.object(entry_planner, 'simulate_position', side_effect=fake_sim):
            plan(ticks, 100.0, [12], 20.0)
        self.assertEqual(dict(calls), {
            'two_sided': 25,
            'one_sided_usdc': 12,
            'one_sided_hype': 12,
        })

    def test_default_cli_uses_range_pcts(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        with patch.object(entry_planner, 'latest_window', return_value=(ticks, None, None, 20.0)):
            with patch.object(sys, 'argv', ['entry_planner.py', '--pool', 'POOL', '--usd', '100', '--range-pcts', '2.4']):
                buf = StringIO()
                with redirect_stdout(buf):
                    self.assertEqual(entry_planner.main(), 0)
        payload = json.loads(buf.getvalue())
        self.assertEqual({row['radius'] for row in payload['rows']}, {12})
        self.assertEqual({row['price_range_pct'] for row in payload['rows']}, {2.4})

    def test_explicit_radii_cli_matches_fixed_radius_plan(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        expected_rows = plan(ticks, 100.0, [12], 20.0, window_hours=24)['rows']
        with patch.object(entry_planner, 'latest_window', return_value=(ticks, None, None, 20.0)):
            with patch.object(sys, 'argv', ['entry_planner.py', '--pool', 'POOL', '--usd', '100', '--hours', '24', '--radii', '12']):
                buf = StringIO()
                with redirect_stdout(buf):
                    self.assertEqual(entry_planner.main(), 0)
        self.assertEqual(json.loads(buf.getvalue())['rows'], expected_rows)

    def test_fees_accrue_only_in_range(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        rows = {(r['side'], r['radius']): r for r in plan(ticks, 100.0, [12], 20.0)['rows']}
        self.assertGreater(rows[('two_sided', 12)]['fees_usd'], 0.0)
        self.assertGreater(rows[('one_sided_hype', 12)]['fees_usd'], 0.0)
        self.assertEqual(rows[('one_sided_usdc', 12)]['fees_usd'], 0.0)

    def test_fee_model_coverage_pct_reports_bin_depth_share(self):
        ticks = [tick(i, 100.0, active_bin_depth=50.0 if i < 6 else None) for i in range(13)]
        rows = {(r['side'], r['radius']): r for r in plan(ticks, 100.0, [3], 20.0)['rows']}
        self.assertEqual(rows[('two_sided', 3)]['fee_model_coverage_pct'], 50.0)
        self.assertEqual(rows[('one_sided_usdc', 3)]['fee_model_coverage_pct'], 0.0)

    def test_insufficient_ticks(self):
        self.assertEqual(plan([tick(0, 100.0), tick(1, 100.0)], 100.0, [5], 20.0),
                         {'ok': False, 'reason': 'insufficient_ticks'})

    def test_no_pool_tvl_in_window_fails_closed(self):
        ticks = [tick(i, 100.0 * (1.002 ** i), tvl=None) for i in range(24)]
        self.assertEqual(plan(ticks, 100.0, [12], 20.0),
                         {'ok': False, 'reason': 'no_pool_tvl_in_window'})


if __name__ == '__main__':
    unittest.main()
