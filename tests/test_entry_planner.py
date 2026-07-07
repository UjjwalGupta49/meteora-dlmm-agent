import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from sim import entry_planner
from sim.entry_planner import blend_rows, plan, radii_for_range_pcts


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


def planner_row(side, price_range_pct, net, velocity, coverage=100.0, active=100.0, radius=12, shape='spot'):
    return {
        'side': side,
        'radius': radius,
        'width_bins': 2 * radius + 1 if side == 'two_sided' else radius,
        'price_range_pct': price_range_pct,
        'shape': shape,
        'fee_velocity_usd_per_hour': velocity,
        'net_usd': net,
        'fee_model_coverage_pct': coverage,
        'active_pct': active,
    }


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
        expected = {
            'pool': 'POOL',
            'window_hours': 24.0,
            'ticks': 24,
            'rows': plan(ticks, 100.0, [12], 20.0, window_hours=24)['rows'],
            'how_to_use': entry_planner.HOW_TO_USE,
        }
        with patch.object(entry_planner, 'latest_window', return_value=(ticks, None, None, 20.0)):
            with patch.object(sys, 'argv', ['entry_planner.py', '--pool', 'POOL', '--usd', '100', '--hours', '24', '--radii', '12']):
                buf = StringIO()
                with redirect_stdout(buf):
                    self.assertEqual(entry_planner.main(), 0)
        self.assertEqual(json.loads(buf.getvalue()), expected)

    def test_cli_without_usd_sweep_has_no_size_curve(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        with patch.object(entry_planner, 'latest_window', return_value=(ticks, None, None, 20.0)):
            with patch.object(sys, 'argv', ['entry_planner.py', '--pool', 'POOL', '--usd', '100', '--radii', '12']):
                buf = StringIO()
                with redirect_stdout(buf):
                    self.assertEqual(entry_planner.main(), 0)
        self.assertNotIn('size_curve', json.loads(buf.getvalue()))

    def test_size_curve_declines_with_shallow_active_bin_depth(self):
        ticks = [tick(i, 100.0, fee=100.0, active_bin_depth=500.0) for i in range(13)]
        sweep = [100.0, 400.0, 1600.0]
        curve = entry_planner.size_curve_for_rows(
            [planner_row('two_sided', 0.2, net=1.0, velocity=0.0, radius=1)],
            'net_usd',
            [{'ticks': ticks, 'bin_step': 20.0, 'hours': 12.0}],
            sweep,
            0.5,
        )['two_sided']

        points = curve['points']
        self.assertGreater(points[0]['velocity_per_dollar'], points[1]['velocity_per_dollar'])
        self.assertGreater(points[1]['velocity_per_dollar'], points[2]['velocity_per_dollar'])

        expected_velocities = [round(100.0 * usd / (1500.0 + usd), 6) for usd in sweep]
        expected_marginals = [
            round(expected_velocities[0] / sweep[0], 12),
            round((expected_velocities[1] - expected_velocities[0]) / (sweep[1] - sweep[0]), 12),
            round((expected_velocities[2] - expected_velocities[1]) / (sweep[2] - sweep[1]), 12),
        ]
        self.assertEqual([p['fee_velocity_usd_per_hour'] for p in points], expected_velocities)
        self.assertEqual([p['marginal_velocity_per_dollar'] for p in points], expected_marginals)
        self.assertEqual(curve['max_economic_usd'], 400.0)

    def test_size_curve_stays_flat_with_deep_active_bin_depth(self):
        ticks = [tick(i, 100.0, fee=1_000_000.0, active_bin_depth=1e9) for i in range(13)]
        curve = entry_planner.size_curve_for_rows(
            [planner_row('two_sided', 0.2, net=1.0, velocity=0.0, radius=1)],
            'net_usd',
            [{'ticks': ticks, 'bin_step': 20.0, 'hours': 12.0}],
            [100.0, 400.0, 1600.0],
            0.5,
        )['two_sided']

        points = curve['points']
        self.assertAlmostEqual(points[0]['velocity_per_dollar'], points[-1]['velocity_per_dollar'], places=8)
        self.assertEqual(curve['max_economic_usd'], 1600.0)

    def test_blend_rows_joins_equal_side_and_range(self):
        rows = blend_rows({
            '24': [
                planner_row('two_sided', 2.4, net=8.0, velocity=4.0, coverage=90.0, active=75.0),
                planner_row('one_sided_hype', 3.6, net=20.0, velocity=2.0, coverage=80.0, active=60.0, radius=18),
                planner_row('one_sided_usdc', 2.4, net=100.0, velocity=100.0),
            ],
            '6': [
                planner_row('two_sided', 2.4, net=12.0, velocity=10.0, coverage=70.0, active=50.0),
                planner_row('one_sided_hype', 3.6, net=4.0, velocity=4.0, coverage=95.0, active=20.0, radius=18),
            ],
        })

        self.assertEqual([r['side'] for r in rows], ['one_sided_hype', 'two_sided'])
        self.assertEqual(rows[0], {
            'side': 'one_sided_hype',
            'radius': 18,
            'width_bins': 18,
            'price_range_pct': 3.6,
            'shape': 'spot',
            'blended_fee_velocity_usd_per_hour': 3.0,
            'blended_net_usd': 12.0,
            'fee_model_coverage_pct': 80.0,
            'fee_velocity_usd_per_hour_24h': 2.0,
            'active_pct_24h': 60.0,
            'fee_velocity_usd_per_hour_6h': 4.0,
            'active_pct_6h': 20.0,
        })
        self.assertEqual(rows[1]['blended_fee_velocity_usd_per_hour'], 7.0)
        self.assertEqual(rows[1]['blended_net_usd'], 10.0)
        self.assertEqual(rows[1]['fee_model_coverage_pct'], 70.0)
        self.assertNotIn('one_sided_usdc', {r['side'] for r in rows})

    def test_blend_rows_excludes_rows_missing_from_one_window(self):
        self.assertEqual(blend_rows({
            '24': [planner_row('two_sided', 2.4, net=1.0, velocity=1.0)],
            '6': [planner_row('one_sided_hype', 2.4, net=100.0, velocity=100.0)],
        }), [])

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

    def test_default_plan_rows_have_spot_shape(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        rows = plan(ticks, 100.0, [12], 20.0)['rows']
        self.assertTrue(rows)
        self.assertTrue(all(row['shape'] == 'spot' for row in rows))

    def test_default_cli_rows_have_spot_shape(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        with patch.object(entry_planner, 'latest_window', return_value=(ticks, None, None, 20.0)):
            with patch.object(sys, 'argv', ['entry_planner.py', '--pool', 'POOL', '--usd', '100', '--radii', '12']):
                buf = StringIO()
                with redirect_stdout(buf):
                    self.assertEqual(entry_planner.main(), 0)
        payload = json.loads(buf.getvalue())
        self.assertTrue(all(row['shape'] == 'spot' for row in payload['rows']))

    def test_shapes_cli_sweeps_multiple_shapes(self):
        ticks = [tick(i, 100.0 * (1.002 ** i)) for i in range(24)]
        rows = plan(ticks, 100.0, [12], 20.0, shapes=['spot', 'curve', 'bid_ask'])['rows']
        shapes = {row['shape'] for row in rows}
        self.assertEqual(shapes, {'spot', 'curve', 'bid_ask'})
        self.assertEqual(len(rows), 9)


if __name__ == '__main__':
    unittest.main()
