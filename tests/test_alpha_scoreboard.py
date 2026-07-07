"""Tests for scripts/alpha_scoreboard.py."""
import json
import unittest
import tempfile
from pathlib import Path

import scripts.alpha_scoreboard as sb


def market_packet(ts_ms=1_000_000, hype_price=60.0, positions=None, pools=None):
    return {
        'ts_ms': ts_ms,
        'derived': {
            'hype_price_usd': hype_price,
            'wallet': {'usdc_balance': 100.0, 'hype_balance': 1.0, 'sol_balance': 0.5},
            'positions': positions or [],
            'pools': pools or [],
        },
    }


class AlphaScoreboardTests(unittest.TestCase):
    hour = 3600 * 1000
    day = 24 * hour

    def setUp(self):
        self.old_root = sb.ROOT
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        sb.ROOT = self.root
        for name in ('state', 'history', 'research'):
            (self.root / name).mkdir()

    def tearDown(self):
        sb.ROOT = self.old_root
        self.temp.cleanup()

    def paths(self):
        return {
            'packet': self.root / 'state/latest_market_packet.json',
            'baseline': self.root / 'state/equity_baseline.json',
            'equity': self.root / 'history/equity_curve.jsonl',
        }

    def test_missing_files_yield_nulls(self):
        report = sb.build_scoreboard(
            self.paths()['packet'],
            self.paths()['baseline'],
            self.paths()['equity'],
            now_ms=10_000_000_000,
        )
        self.assertIsNone(report['pnl_vs_hold_hype_usd'])
        self.assertIsNone(report['pnl_vs_hold_hype_24h_delta_usd'])
        self.assertIsNone(report['owned_position_fee_yield_pct_day'])
        self.assertEqual(report['owned_pools_24h_fee_tvl_pct'], [])
        self.assertEqual(report['best_available_pools_24h_fee_tvl_pct'], [])
        score_metrics = report['judgment']['score_metrics']
        self.assertIn('pnl_vs_hold_hype_usd', score_metrics)
        self.assertIn('owned_pools_24h_fee_tvl_pct', score_metrics)
        self.assertIn('best_available_pools_24h_fee_tvl_pct', score_metrics)
        self.assertNotIn('owned_position_fee_yield_pct_day', score_metrics)
        self.assertIn('owned_position_fee_yield_pct_day', report['judgment']['diagnostic_fields'])

    def test_pnl_vs_hold_hype_with_baseline(self):
        p = self.paths()
        packet = market_packet(ts_ms=10_000_000_000, hype_price=60.0)
        p['packet'].write_text(json.dumps(packet))
        p['baseline'].write_text(json.dumps({
            'inception_ts_ms': 9_000_000_000,
            'total_usd': 1000.0,
            'hype_price_usd': 50.0,
            'passive_lp_fees_usd': 0.0,
            'passive_lp_last_ts_ms': 9_000_000_000,
        }))
        report = sb.build_scoreboard(p['packet'], p['baseline'], p['equity'])
        # total = 100 usdc + 60 hype + 0 positions = 160; bench_hold_hype = 1000 * (60/50) = 1200
        self.assertAlmostEqual(report['pnl_vs_hold_hype_usd'], 160.0 - 1200.0, places=2)
        self.assertAlmostEqual(report['equity_hype'], 160.0 / 60.0, places=4)

    def test_missing_baseline_keeps_inventory_null_pnl(self):
        p = self.paths()
        p['packet'].write_text(json.dumps(market_packet()))
        report = sb.build_scoreboard(p['packet'], p['baseline'], p['equity'])
        self.assertIsNone(report['pnl_vs_hold_hype_usd'])
        self.assertIsNotNone(report['equity_hype'])
        self.assertIsNotNone(report['hype_share_pct_current'])

    def test_24h_pnl_delta_from_equity_curve(self):
        p = self.paths()
        ts = 10_000_000_000
        p['packet'].write_text(json.dumps(market_packet(ts_ms=ts, hype_price=60.0)))
        p['baseline'].write_text(json.dumps({
            'inception_ts_ms': ts - self.day,
            'total_usd': 160.0,
            'hype_price_usd': 60.0,
            'passive_lp_fees_usd': 0.0,
            'passive_lp_last_ts_ms': ts - self.day,
        }))
        p['equity'].write_text(''.join(
            json.dumps(row) + '\n' for row in [
                {'ts_ms': ts - 20 * self.hour, 'pnl_vs_hold_hype': 10.0},
                {'ts_ms': ts - 2 * self.hour, 'pnl_vs_hold_hype': 25.0},
            ]
        ))
        report = sb.build_scoreboard(p['packet'], p['baseline'], p['equity'], now_ms=ts)
        self.assertAlmostEqual(report['pnl_vs_hold_hype_usd'], 0.0, places=2)
        self.assertAlmostEqual(report['pnl_vs_hold_hype_24h_delta_usd'], -10.0, places=2)

    def test_owned_fee_yield_and_pool_rankings(self):
        p = self.paths()
        positions = [
            {'pool': 'POOL-A', 'value_usd': 200.0, 'position_fee_velocity_usd_per_hour': 0.5},
            {'pool': 'POOL-B', 'value_usd': 100.0, 'position_fee_velocity_usd_per_hour': 0.1},
        ]
        pools = [
            {'pool': 'POOL-A', 'pair_ok': True, 'tvl_usd': 1000.0, 'fee_velocity_usd_per_hour': 2.0},
            {'pool': 'POOL-B', 'pair_ok': True, 'tvl_usd': 500.0, 'fee_velocity_usd_per_hour': 0.5},
            {'pool': 'POOL-C', 'pair_ok': True, 'tvl_usd': 200.0, 'fee_velocity_usd_per_hour': 1.0},
        ]
        p['packet'].write_text(json.dumps(market_packet(positions=positions, pools=pools)))
        report = sb.build_scoreboard(p['packet'], p['baseline'], p['equity'])
        # (0.5*24 + 0.1*24) / 300 * 100 = 4.8
        self.assertAlmostEqual(report['owned_position_fee_yield_pct_day'], 4.8, places=2)
        owned = {row['pool']: row['fee_tvl_pct_24h'] for row in report['owned_pools_24h_fee_tvl_pct']}
        self.assertAlmostEqual(owned['POOL-A'], 4.8, places=2)
        self.assertAlmostEqual(owned['POOL-B'], 2.4, places=2)
        best = report['best_available_pools_24h_fee_tvl_pct']
        self.assertEqual(best[0]['pool'], 'POOL-C')
        self.assertAlmostEqual(best[0]['fee_tvl_pct_24h'], 12.0, places=2)
        score_metrics = report['judgment']['score_metrics']
        self.assertIn('owned_pools_24h_fee_tvl_pct', score_metrics)
        self.assertNotIn('owned_position_fee_yield_pct_day', score_metrics)
        self.assertIn('owned_position_fee_yield_pct_day', report['judgment']['diagnostic_fields'])

    def test_pool_fee_tvl_from_explicit_field(self):
        self.assertAlmostEqual(sb.pool_fee_tvl_pct_24h({'fee_tvl_pct_24h': 1.25}), 1.25)
        self.assertAlmostEqual(
            sb.pool_fee_tvl_pct_24h({'fees_24h_usd': 12.0, 'tvl_usd': 400.0}),
            3.0,
        )

    def test_main_writes_output(self):
        p = self.paths()
        p['packet'].write_text(json.dumps(market_packet()))
        out = self.root / 'research/alpha_scoreboard.json'
        import sys
        from unittest.mock import patch
        argv = [
            'alpha_scoreboard.py',
            '--packet', str(p['packet']),
            '--baseline', str(p['baseline']),
            '--equity', str(p['equity']),
            '--out', str(out),
            '--print-summary',
        ]
        with patch.object(sys, 'argv', argv):
            self.assertEqual(sb.main(), 0)
        self.assertTrue(out.exists())
        written = json.loads(out.read_text())
        self.assertIn('judgment', written)
        self.assertIn('generated_at_ms', written)


if __name__ == '__main__':
    unittest.main()
