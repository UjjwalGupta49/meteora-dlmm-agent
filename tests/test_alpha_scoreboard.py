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


class CoreMetricsTests(unittest.TestCase):
    hour = 3600 * 1000
    day = 24 * hour

    def setUp(self):
        self.old_root = sb.ROOT
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        sb.ROOT = self.root
        for name in ('state', 'history', 'research', 'logs', 'config'):
            (self.root / name).mkdir()

    def tearDown(self):
        sb.ROOT = self.old_root
        self.temp.cleanup()

    def paths(self):
        return {
            'packet': self.root / 'state/latest_market_packet.json',
            'baseline': self.root / 'state/equity_baseline.json',
            'equity': self.root / 'history/equity_curve.jsonl',
            'income': self.root / 'history/income_ledger.jsonl',
            'ledger': self.root / 'history/position_ledger.jsonl',
            'decisions': self.root / 'logs/decisions.jsonl',
            'paper': self.root / 'research/paper_summary.json',
            'pools': self.root / 'config/pools.json',
        }

    def build(self, now_ms=10_000_000_000):
        p = self.paths()
        return sb.build_scoreboard(
            p['packet'], p['baseline'], p['equity'], now_ms=now_ms,
            income_ledger_path=p['income'],
            position_ledger_path=p['ledger'],
            decisions_path=p['decisions'],
            paper_summary_path=p['paper'],
            pools_path=p['pools'],
        )

    def test_income_metrics_from_fixture(self):
        p = self.paths()
        now = 10_000_000_000
        rows = [
            {'ts_ms': now - 10 * self.day, 'claimed_usd': 99.0, 'running_total_usd': 99.0},
            {'ts_ms': now - 2 * self.day, 'claimed_usd': 10.0, 'running_total_usd': 10.0},
            {'ts_ms': now - 1 * self.day, 'claimed_usd': 5.5, 'running_total_usd': 15.5},
        ]
        p['income'].write_text(''.join(json.dumps(r) + '\n' for r in rows))
        cm = self.build(now_ms=now)['core_metrics']
        # 10 + 5.5 in window; 99 outside 7d
        self.assertAlmostEqual(cm['income_swept_usd_7d'], 15.5, places=4)
        self.assertAlmostEqual(cm['income_running_total_usd'], 15.5, places=4)

    def test_midcap_net_pct_per_day_from_fixture(self):
        p = self.paths()
        p['pools'].write_text(json.dumps({'pools': ['CORE-POOL']}))
        opened = 1_000_000_000
        closed = opened + 2 * self.day
        rows = [
            {
                'status': 'closed', 'pool': 'MID-A',
                'realized_pnl_estimate_usd': 20.0, 'entry_value_usd': 1000.0,
                'first_seen_ms': opened, 'last_seen_ms': closed,
            },
            {
                'status': 'closed', 'pool': 'MID-B',
                'realized_pnl_estimate_usd': 10.0, 'entry_value_usd': 500.0,
                'first_seen_ms': opened, 'last_seen_ms': closed,
            },
            {'status': 'closed', 'pool': 'CORE-POOL', 'realized_pnl_estimate_usd': 999.0,
             'entry_value_usd': 100.0, 'first_seen_ms': opened, 'last_seen_ms': closed},
            {'status': 'open', 'pool': 'MID-C', 'realized_pnl_estimate_usd': 50.0,
             'entry_value_usd': 100.0, 'first_seen_ms': opened, 'last_seen_ms': closed},
        ]
        p['ledger'].write_text(''.join(json.dumps(r) + '\n' for r in rows))
        cm = self.build()['core_metrics']
        # MID-A: 20/1000/2*100 = 1.0; MID-B: 10/500/2*100 = 1.0 → mean 1.0
        self.assertAlmostEqual(cm['midcap_net_pct_per_day'], 1.0, places=4)

    def test_stop_out_rate_from_fixture(self):
        p = self.paths()
        p['pools'].write_text(json.dumps({'pools': ['CORE']}))
        decisions = [
            {'action': 'close', 'pool': 'MID', 'position': 'P1', 'reason': 'net_pnl_stop hit'},
            {'action': 'close', 'pool': 'MID', 'position': 'P2', 'reason': 'thesis complete'},
            {'action': 'close', 'pool': 'MID', 'position': 'P3', 'wake_reasons': ['full_fill_below_floor']},
            {'action': 'close', 'pool': 'CORE', 'position': 'P4', 'reason': 'net_pnl_stop'},
            {'action': 'enter', 'pool': 'MID', 'position': 'P5'},
        ]
        p['decisions'].write_text(''.join(json.dumps(r) + '\n' for r in decisions))
        cm = self.build()['core_metrics']
        sor = cm['stop_out_rate']
        self.assertEqual(sor['stops'], 2)
        self.assertEqual(sor['closes'], 3)
        self.assertAlmostEqual(sor['rate'], 2 / 3, places=4)

    def test_scanner_precision_from_fixture(self):
        p = self.paths()
        p['paper'].write_text(json.dumps({'precision_24h': 0.625}))
        cm = self.build()['core_metrics']
        self.assertAlmostEqual(cm['scanner_precision_24h'], 0.625, places=4)

    def test_max_drawdown_skips_corrupt_ticks(self):
        p = self.paths()
        rows = [
            {'ts_ms': 1, 'total_usd': 1000},
            {'ts_ms': 2, 'total_usd': 1100},
            {'ts_ms': 3, 'total_usd': 1.2},
            {'ts_ms': 4, 'total_usd': 900},
            {'ts_ms': 5, 'total_usd': 1050},
        ]
        p['equity'].write_text(''.join(json.dumps(r) + '\n' for r in rows))
        cm = self.build()['core_metrics']
        # peak 1100, trough 900 → (1100-900)/1100*100 = 18.1818...
        self.assertAlmostEqual(cm['max_drawdown_pct'], 18.18, places=2)

    def test_all_sources_missing_fails_open(self):
        report = self.build()
        cm = report['core_metrics']
        self.assertIsNone(cm['income_swept_usd_7d'])
        self.assertIsNone(cm['income_running_total_usd'])
        self.assertIsNone(cm['midcap_net_pct_per_day'])
        self.assertIsNone(cm['stop_out_rate']['rate'])
        self.assertIsNone(cm['scanner_precision_24h'])
        self.assertIsNone(cm['max_drawdown_pct'])
        self.assertEqual(
            sorted(cm['missing_sources']),
            sorted(['decisions', 'equity_curve', 'income_ledger', 'paper_summary',
                    'pools', 'position_ledger']),
        )

    def test_stop_out_rate_denominator_zero(self):
        p = self.paths()
        p['pools'].write_text(json.dumps({'pools': []}))
        p['decisions'].write_text(json.dumps({
            'action': 'enter', 'pool': 'MID', 'position': 'P1',
        }) + '\n')
        cm = self.build()['core_metrics']
        sor = cm['stop_out_rate']
        self.assertEqual(sor['stops'], 0)
        self.assertEqual(sor['closes'], 0)
        self.assertIsNone(sor['rate'])

    def test_weekly_line_with_nulls(self):
        cm = {
            'income_swept_usd_7d': None,
            'midcap_net_pct_per_day': None,
            'stop_out_rate': {'stops': None, 'closes': None, 'rate': None},
            'scanner_precision_24h': None,
            'max_drawdown_pct': None,
        }
        line = sb.format_weekly_core_line(cm)
        self.assertEqual(
            line,
            'income —/7d | midcap —%/d | stops —/— | scanner —% | maxDD —%',
        )

    def test_push_weekly_invokes_notify_runner(self):
        p = self.paths()
        p['packet'].write_text(json.dumps(market_packet()))
        p['paper'].write_text(json.dumps({'precision_24h': 0.5}))
        captured = []

        def fake_runner(cmd):
            captured.append(cmd)
            return 0

        sb.push_weekly_core_metrics('income $1/7d | test', notify_runner=fake_runner)
        self.assertEqual(len(captured), 1)
        cmd = captured[0]
        self.assertEqual(cmd[0:2], ['python3', 'scripts/notify.py'])
        self.assertIn('--event', cmd)
        self.assertIn('weekly_core_metrics', cmd)
        self.assertIn('--dedupe-key', cmd)
        self.assertIn('weekly_core', cmd)
        self.assertIn('--min-interval-seconds', cmd)
        self.assertIn('518400', cmd)

    def test_push_weekly_main_flag(self):
        p = self.paths()
        p['packet'].write_text(json.dumps(market_packet()))
        out = self.root / 'research/alpha_scoreboard.json'
        captured = []
        import sys
        from unittest.mock import patch

        argv = [
            'alpha_scoreboard.py',
            '--packet', str(p['packet']),
            '--baseline', str(p['baseline']),
            '--equity', str(p['equity']),
            '--out', str(out),
            '--push-weekly',
        ]
        with patch.object(sys, 'argv', argv), patch.object(
            sb, 'push_weekly_core_metrics', side_effect=lambda msg, **kw: captured.append(msg),
        ):
            self.assertEqual(sb.main(), 0)
        self.assertEqual(len(captured), 1)
        self.assertIn('income', captured[0])

    def test_max_drawdown_large_equity_stream(self):
        p = self.paths()
        rows = []
        value = 1000.0
        peak = 1000.0
        max_dd = 0.0
        for i in range(10_000):
            if i % 100 == 50:
                value = peak * 0.95
            elif i % 100 == 0:
                value = peak * 1.01
                peak = value
            else:
                value = peak * 0.999
            if peak > 0:
                dd = (peak - value) / peak * 100.0
                if dd > max_dd:
                    max_dd = dd
            rows.append({'ts_ms': i, 'total_usd': round(value, 2)})
        p['equity'].write_text(''.join(json.dumps(r) + '\n' for r in rows))
        cm = self.build()['core_metrics']
        self.assertAlmostEqual(cm['max_drawdown_pct'], round(max_dd, 4), places=2)

    def test_compact_summary_includes_core_metrics(self):
        report = self.build()
        summary = sb.compact_summary(report)
        self.assertEqual(summary['core_metrics'], report['core_metrics'])


if __name__ == '__main__':
    unittest.main()
