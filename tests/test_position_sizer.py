import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import position_sizer
from scripts.position_sizer import size_position


POLICY = {
    'owner': 'meteoratrader',
    'kelly_fraction': 0.35,
    'max_position_fraction_of_equity': 0.35,
    'deployment_max_fraction': 0.85,
    'min_position_usd': 25,
}
PERMISSIVE_POSTURE = {'regime': 'neutral', 'ceiling': 1.0, 'source': 'test'}


def planner(velocity=0.002, size_curve=True):
    out = {
        'usd': 100.0,
        'window_hours': 24.0,
        'rows': [{
            'side': 'two_sided',
            'expected_fee_velocity_per_dollar_per_hour': velocity,
            'active_pct': 50.0,
            'inventory_delta_usd': -1.2,
        }],
    }
    if size_curve:
        out['size_curve'] = {'max_economic_usd': 400.0}
    return out


def packet(open_book=300.0):
    return {
        'ts_ms': 1,
        'derived': {
            'hype_price_usd': 100.0,
            'wallet': {'usdc_balance': 1000.0, 'hype_balance': 2.0},
            'positions': [{'position': 'P1', 'value_usd': open_book}],
        },
    }


def trends(vol_bps=200.0):
    return {'volatility_regime_now': {'current_1h_vol_5m_bps': vol_bps}}


def real_multi_window_planner():
    return {
        'pool': 'HYPE-USDC',
        'windows': {
            '6': {
                'ticks': 12,
                'rows': [{
                    'side': 'two_sided',
                    'radius': 12,
                    'width_bins': 25,
                    'price_range_pct': 2.4,
                    'fees_usd': 1.2,
                    'inventory_delta_usd': -1.2,
                    'net_usd': 0.0,
                    'active_pct': 50.0,
                    'fee_model_coverage_pct': 100.0,
                    'fee_velocity_usd_per_hour': 0.2,
                }],
            },
            '24': {
                'ticks': 48,
                'rows': [{
                    'side': 'two_sided',
                    'radius': 12,
                    'width_bins': 25,
                    'price_range_pct': 2.4,
                    'fees_usd': 4.8,
                    'inventory_delta_usd': -1.2,
                    'net_usd': 3.6,
                    'active_pct': 50.0,
                    'fee_model_coverage_pct': 100.0,
                    'fee_velocity_usd_per_hour': 0.2,
                }],
            },
        },
        'blended_rows': [{
            'side': 'two_sided',
            'radius': 12,
            'width_bins': 25,
            'price_range_pct': 2.4,
            'blended_fee_velocity_usd_per_hour': 0.2,
            'blended_inventory_delta_usd': -1.2,
            'blended_net_usd': 1.8,
            'fee_model_coverage_pct': 100.0,
            'fee_velocity_usd_per_hour_6h': 0.2,
            'active_pct_6h': 50.0,
            'fee_velocity_usd_per_hour_24h': 0.2,
            'active_pct_24h': 50.0,
        }],
        'size_curve': {
            'two_sided': {
                'shape': {
                    'radius': 12,
                    'price_range_pct': 2.4,
                    'width_bins': 25,
                },
                'points': [
                    {
                        'usd': 100.0,
                        'fee_velocity_usd_per_hour': 0.2,
                        'velocity_per_dollar': 0.002,
                        'marginal_velocity_per_dollar': 0.002,
                    },
                    {
                        'usd': 350.0,
                        'fee_velocity_usd_per_hour': 0.55,
                        'velocity_per_dollar': 0.001571428571,
                        'marginal_velocity_per_dollar': 0.0014,
                    },
                ],
                'max_economic_usd': 350.0,
            },
        },
        'how_to_use': 'real multi-window planner output shape',
    }


class PositionSizerTests(unittest.TestCase):
    def test_three_bounds_and_marginal_min_selection(self):
        out = size_position(
            planner(), POLICY, packet(), trends(), 'two_sided',
            median_lifetime_hours=21.0, posture_view=PERMISSIVE_POSTURE,
        )
        self.assertAlmostEqual(out['equity_usd'], 1500.0)
        self.assertAlmostEqual(out['expected_fee_velocity_per_dollar_per_hour'], 0.002)
        self.assertAlmostEqual(out['active_fraction'], 0.5)
        self.assertAlmostEqual(out['il_per_dollar_per_hour'], 1.2 / 100.0 / 24.0)
        self.assertAlmostEqual(out['edge_per_dollar_per_hour'], 0.0005)
        self.assertAlmostEqual(out['variance_proxy'], 0.02 ** 2)
        self.assertAlmostEqual(out['kelly_raw_fraction'], 1.25)
        self.assertAlmostEqual(out['edge_bound_usd'], 656.25)
        self.assertAlmostEqual(out['marginal_bound_usd'], 400.0)
        self.assertAlmostEqual(out['risk_budget_bound_usd'], 525.0)
        self.assertAlmostEqual(out['deployment_headroom_usd'], 975.0)
        self.assertAlmostEqual(out['posture_headroom_usd'], 1200.0)
        self.assertEqual(out['posture'], PERMISSIVE_POSTURE)
        self.assertEqual(out['binding_constraint'], 'marginal_bound_usd')
        self.assertAlmostEqual(out['recommended_usd'], 400.0)

    def test_cli_reads_temp_file_fixtures(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            planner_path = root / 'planner.json'
            policy_path = root / 'policy.json'
            packet_path = root / 'packet.json'
            trends_path = root / 'trends.json'
            planner_path.write_text(json.dumps(planner()))
            policy_path.write_text(json.dumps(POLICY))
            packet_path.write_text(json.dumps(packet()))
            trends_path.write_text(json.dumps(trends()))
            argv = [
                'position_sizer.py', '--planner-json', str(planner_path), '--side', 'two_sided',
                '--policy', str(policy_path), '--packet', str(packet_path), '--trends', str(trends_path),
                '--posture', str(root / 'absent_posture.json'), '--posture-state', str(root / 'posture_state.json'),
            ]
            buf = StringIO()
            with patch.object(sys, 'argv', argv), redirect_stdout(buf):
                self.assertEqual(position_sizer.main(), 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out['planner_json_path'], str(planner_path))
        self.assertAlmostEqual(out['edge_bound_usd'], 656.25)
        self.assertEqual(out['posture']['source'], 'default_stale')
        self.assertAlmostEqual(out['posture']['ceiling'], 0.5)
        self.assertAlmostEqual(out['posture_headroom_usd'], 450.0)
        self.assertAlmostEqual(out['recommended_usd'], 400.0)

    def test_degrades_without_size_curve(self):
        out = size_position(
            planner(size_curve=False), POLICY, packet(), trends(), 'two_sided',
            median_lifetime_hours=21.0, posture_view=PERMISSIVE_POSTURE,
        )
        self.assertIsNone(out['marginal_bound_usd'])
        self.assertEqual(out['binding_constraint'], 'risk_budget_bound_usd')
        self.assertAlmostEqual(out['recommended_usd'], 525.0)

    def test_zero_recommendation_when_edge_too_thin_for_fixed_cost(self):
        out = size_position(
            planner(velocity=0.0011, size_curve=False), POLICY, packet(), trends(), 'two_sided',
            median_lifetime_hours=21.0, posture_view=PERMISSIVE_POSTURE,
        )
        self.assertGreater(out['edge_bound_usd'], POLICY['min_position_usd'])
        self.assertEqual(out['binding_constraint'], 'fixed_cost_check')
        self.assertEqual(out['recommended_usd'], 0.0)

    def test_deployment_headroom_clamps_size(self):
        out = size_position(
            planner(velocity=0.004, size_curve=False), POLICY, packet(open_book=1300.0), trends(), 'two_sided',
            median_lifetime_hours=21.0, posture_view=PERMISSIVE_POSTURE,
        )
        self.assertAlmostEqual(out['equity_usd'], 2500.0)
        self.assertAlmostEqual(out['deployment_headroom_usd'], 825.0)
        self.assertEqual(out['binding_constraint'], 'deployment_headroom_usd')
        self.assertAlmostEqual(out['recommended_usd'], 825.0)

    def test_real_multi_window_planner_shape_uses_side_size_curve(self):
        real_planner = real_multi_window_planner()
        row = real_planner['blended_rows'][0]
        out = size_position(
            real_planner, POLICY, packet(), trends(), 'two_sided',
            median_lifetime_hours=21.0, fallback_usd=100.0, posture_view=PERMISSIVE_POSTURE,
        )
        self.assertAlmostEqual(
            position_sizer.fee_per_dollar(row, real_planner, 'two_sided'),
            real_planner['size_curve']['two_sided']['points'][0]['velocity_per_dollar'],
        )
        self.assertAlmostEqual(out['marginal_bound_usd'], 350.0)
        self.assertAlmostEqual(out['il_per_dollar_per_hour'], 1.2 / 100.0 / 24.0)
        self.assertGreater(out['recommended_usd'], 0.0)
        self.assertEqual(out['binding_constraint'], 'marginal_bound_usd')
        self.assertAlmostEqual(out['edge_bound_usd'], 656.25)
        self.assertAlmostEqual(out['risk_budget_bound_usd'], 525.0)
        self.assertAlmostEqual(out['deployment_headroom_usd'], 975.0)
        self.assertAlmostEqual(out['recommended_usd'], 350.0)

    def test_open_book_can_be_the_deployment_clamp(self):
        pkt = {
            'ts_ms': 1,
            'derived': {
                'hype_price_usd': 100.0,
                'wallet': {'usdc_balance': 100.0, 'hype_balance': 0.0},
                'positions': [{'position': 'P1', 'value_usd': 900.0}],
            },
        }
        out = size_position(
            planner(velocity=0.004, size_curve=False), POLICY, pkt, trends(), 'two_sided',
            median_lifetime_hours=21.0, posture_view=PERMISSIVE_POSTURE,
        )
        self.assertAlmostEqual(out['equity_usd'], 1000.0)
        self.assertAlmostEqual(out['deployment_headroom_usd'], 0.0)
        self.assertEqual(out['binding_constraint'], 'deployment_headroom_usd')
        self.assertEqual(out['recommended_usd'], 0.0)

    def test_posture_headroom_can_bind(self):
        out = size_position(
            planner(velocity=0.004, size_curve=False), POLICY, packet(open_book=100.0), trends(), 'two_sided',
            median_lifetime_hours=21.0,
            posture_view={'regime': 'bear', 'ceiling': 0.15, 'source': 'smoothed'},
        )
        self.assertAlmostEqual(out['equity_usd'], 1300.0)
        self.assertAlmostEqual(out['posture_headroom_usd'], 95.0)
        self.assertEqual(out['posture']['regime'], 'bear')
        self.assertEqual(out['binding_constraint'], 'posture_headroom_usd')
        self.assertAlmostEqual(out['recommended_usd'], 95.0)


if __name__ == '__main__':
    unittest.main()
