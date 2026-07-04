"""Tests for scripts/rubric_report.py."""
import json
import unittest
import tempfile
from pathlib import Path

import scripts.rubric_report as rr


class RubricReportTests(unittest.TestCase):
    hour = 3600 * 1000
    day = 24 * hour

    def setUp(self):
        self.old_root = rr.ROOT
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        rr.ROOT = self.root
        for name in ('history', 'logs', 'research', 'config', 'state'):
            (self.root / name).mkdir()

    def tearDown(self):
        rr.ROOT = self.old_root
        self.temp.cleanup()

    def paths(self):
        return {
            'ledger': self.root / 'history/position_ledger.jsonl',
            'equity': self.root / 'history/equity_curve.jsonl',
            'grades': self.root / 'history/prediction_grades.jsonl',
            'registry': self.root / 'config/strategy_registry.json',
            'triggers': self.root / 'logs/watcher_triggers.jsonl',
            'decisions': self.root / 'logs/decisions.jsonl',
            'lesson_lint': self.root / 'state/lesson_lint.json',
            'open_positions': self.root / 'state/open_positions.json',
            'limits': self.root / 'config/trading_limits.json',
        }

    def build(self, now_ms=10_000_000_000, **files):
        p = self.paths()
        for key, content in files.items():
            path = p[key]
            if content is None:
                continue
            if isinstance(content, (dict, list)):
                if key == 'open_positions':
                    path.write_text(json.dumps(content))
                else:
                    path.write_text(''.join(json.dumps(r) + '\n' for r in content) if isinstance(content, list) else json.dumps(content))
            else:
                path.write_text(content)
        return rr.build_report(
            p['ledger'], p['equity'], p['grades'], p['registry'], p['triggers'], p['decisions'],
            p['lesson_lint'],
            p['open_positions'], p['limits'],
            now_ms=now_ms,
        )

    def test_missing_files_yield_nulls(self):
        report = self.build()
        for tier in ('tier1', 'tier2', 'tier3'):
            for m in report[tier].values():
                self.assertIsNone(m['value'])
                self.assertIsNone(m['pass'])
        self.assertEqual(report['bars_met'], 0)
        self.assertEqual(report['bars_total'], 0)

    def test_tier1_ledger_weighted_metrics(self):
        ledger = [
            {'entry_value_usd': 200, 'lifetime_hours': 24, 'fee_yield_pct_per_day': 1.5,
             'active_time_pct': 90.0, 'econ_oor_time_pct': 4.0, 'first_seen_ms': 0, 'last_seen_ms': self.hour},
            {'entry_value_usd': 100, 'lifetime_hours': 48, 'fee_yield_pct_per_day': 0.5,
             'active_time_pct': 70.0, 'econ_oor_time_pct': 10.0, 'first_seen_ms': 0, 'last_seen_ms': 2 * self.hour},
        ]
        report = self.build(ledger=ledger, equity=[])
        t1 = report['tier1']
        # dollar-day weighted: row1 200dd @150bps + row2 200dd @50bps -> 100 bps/day
        self.assertAlmostEqual(t1['fee_yield_bps_per_day']['value'], 100.0, places=1)
        self.assertFalse(t1['fee_yield_bps_per_day']['pass'])
        self.assertAlmostEqual(t1['active_capital_pct']['value'], 80.0, places=1)
        self.assertFalse(t1['econ_oor_pct']['pass'])

    def test_tier1_equity_deployment_and_alpha(self):
        t0 = 10_000_000_000
        equity = [
            {'ts_ms': t0 + self.day, 'total_usd': 1000, 'positions_value_usd': 800, 'pnl_vs_5050': 0,
             'bench_hold_5050': 1000},
            {'ts_ms': t0 + 2 * self.day, 'total_usd': 1100, 'positions_value_usd': 990,
             'pnl_vs_5050': 50, 'bench_hold_5050': 1000},
        ]
        report = self.build(now_ms=t0 + 2 * self.day, ledger=[], equity=equity)
        t1 = report['tier1']
        self.assertAlmostEqual(t1['deployment_ratio_pct']['value'], 85.0, places=1)
        self.assertFalse(t1['deployment_ratio_pct']['pass'])
        # 50/1000*10000 bps over 1 day between equity rows = 500 bps/day
        self.assertAlmostEqual(t1['alpha_vs_5050_bps_per_day']['value'], 500.0, places=1)
        self.assertTrue(t1['alpha_vs_5050_bps_per_day']['pass'])
        self.assertIsNone(t1['alpha_vs_hold_hype_bps_per_day']['value'])
        self.assertIsNone(t1['alpha_vs_passive_lp_bps_per_day']['value'])

    def test_tier1_equity_alpha_vs_hold_hype(self):
        t0 = 10_000_000_000
        equity = [
            {'ts_ms': t0, 'total_usd': 1000, 'positions_value_usd': 800,
             'pnl_vs_hold_hype': 0, 'bench_hold_hype': 1000},
            {'ts_ms': t0 + self.day, 'total_usd': 1100, 'positions_value_usd': 900,
             'pnl_vs_hold_hype': 25, 'bench_hold_hype': 1000},
        ]
        report = self.build(now_ms=t0 + self.day, ledger=[], equity=equity)
        metric = report['tier1']['alpha_vs_hold_hype_bps_per_day']
        self.assertAlmostEqual(metric['value'], 250.0, places=1)
        self.assertTrue(metric['pass'])

    def test_tier2_prediction_and_exploration(self):
        grades = [{'verdict': 'hit'}] * 4 + [{'verdict': 'miss'}] * 2
        registry = {'strategies': [
            {'id': 's1', 'enabled': True},
            {'id': 's2', 'enabled': True},
            {'id': 's3', 'enabled': False},
        ]}
        ledger = [
            {'strategy_id': 's1', 'entry_value_usd': 100, 'econ_oor_time_pct': 10,
             'first_seen_ms': 9_999_000_000, 'last_seen_ms': 10_000_000_000},
        ] * 6
        report = self.build(
            now_ms=10_000_000_000,
            grades=grades,
            registry=registry,
            ledger=ledger,
            equity=[],
        )
        pg = report['tier2']['prediction_grading']
        self.assertEqual(pg['value']['graded_total'], 6)
        self.assertAlmostEqual(pg['value']['hit_rate'], 4 / 6, places=3)
        self.assertTrue(pg['pass'])
        cov = report['tier2']['exploration_coverage']
        self.assertEqual(cov['value']['s1'], 6)
        self.assertEqual(cov['value']['s2'], 0)
        self.assertFalse(cov['pass'])

    def test_tier2_dead_capital_window(self):
        now = 10_000_000_000
        ledger = [{
            'entry_value_usd': 100,
            'econ_oor_time_pct': 50.0,
            'first_seen_ms': now - 2 * self.day,
            'last_seen_ms': now,
        }]
        report = self.build(now_ms=now, ledger=ledger, equity=[])
        dead = report['tier2']['dead_capital_dollar_hours_7d']['value']
        # 100 * 48h * 50% = 2400 dollar-hours
        self.assertAlmostEqual(dead, 2400.0, places=0)
        self.assertFalse(report['tier2']['dead_capital_dollar_hours_7d']['pass'])

    def test_tier2_pool_concentration_fails_above_bar(self):
        report = self.build(
            open_positions=[
                {'pool': 'HYPE-USDC', 'value_usd': 31},
                {'pool': 'HYPE-USDC', 'value_usd': 31},
                {'pool': 'SOL-USDC', 'value_usd': 38},
            ],
            limits={'max_pool_share_pct': 60},
        )
        metric = report['tier2']['pool_concentration_pct']
        self.assertEqual(metric['value'], 62.0)
        self.assertEqual(metric['bar'], 60)
        self.assertFalse(metric['pass'])
        self.assertEqual(report['bars_met'], 0)
        self.assertEqual(report['bars_total'], 1)

    def test_tier2_pool_concentration_passes_balanced_book(self):
        report = self.build(
            open_positions=[
                {'pool': 'HYPE-USDC', 'value_usd': 40},
                {'pool': 'SOL-USDC', 'value_usd': 35},
                {'pool': 'JUP-USDC', 'value_usd': 25},
            ],
            limits={'max_pool_share_pct': 60},
        )
        metric = report['tier2']['pool_concentration_pct']
        self.assertEqual(metric['value'], 40.0)
        self.assertTrue(metric['pass'])
        self.assertEqual(report['bars_met'], 1)
        self.assertEqual(report['bars_total'], 1)

    def test_tier2_pool_concentration_empty_book_is_null(self):
        report = self.build(open_positions=[], limits={'max_pool_share_pct': 60})
        metric = report['tier2']['pool_concentration_pct']
        self.assertIsNone(metric['value'])
        self.assertEqual(metric['bar'], 60)
        self.assertIsNone(metric['pass'])
        self.assertEqual(report['bars_total'], 0)

    def test_tier2_pool_concentration_uses_limit_bar(self):
        report = self.build(
            open_positions=[
                {'pool': 'HYPE-USDC', 'value_usd': 55},
                {'pool': 'SOL-USDC', 'value_usd': 45},
            ],
            limits={'max_pool_share_pct': 50},
        )
        metric = report['tier2']['pool_concentration_pct']
        self.assertEqual(metric['value'], 55.0)
        self.assertEqual(metric['bar'], 50)
        self.assertFalse(metric['pass'])

    def test_tier3_wake_schema_quota(self):
        now = 10_000_000_000
        triggers = [{'event': 'no_wake'}] * 9 + [{'event': 'trade_decision_trigger_scheduled'}]
        triggers += [{'event': 'trigger_suppressed_quota_exhausted', 'ts_ms': now - self.hour}]
        decisions = [
            {'ts_ms': now - self.day, 'schema_version': 2},
            {'ts_ms': now - self.hour, 'schema_version': 2},
            {'ts_ms': now - self.hour, 'schema_version': 1},
        ]
        report = self.build(now_ms=now, triggers=triggers, decisions=decisions, ledger=[], equity=[])
        self.assertAlmostEqual(report['tier3']['wake_rate_pct_24h']['value'], 9.09, places=1)
        self.assertTrue(report['tier3']['wake_rate_pct_24h']['pass'])
        self.assertEqual(report['tier3']['quota_suppressed_wakes_recent']['value'], 1)
        self.assertIsNone(report['tier3']['quota_suppressed_wakes_recent']['pass'])
        self.assertAlmostEqual(report['tier3']['decision_schema_completeness_pct']['value'], 66.67, places=1)

    def test_tier3_memory_hygiene_metric(self):
        report = self.build(lesson_lint={'violation_count': 2, 'violations': [{}, {}]}, ledger=[], equity=[])
        metric = report['tier3']['memory_hygiene_violations']
        self.assertEqual(metric['value'], 2)
        self.assertEqual(metric['bar'], 0)
        self.assertFalse(metric['pass'])

    def test_main_writes_output(self):
        p = self.paths()
        p['ledger'].write_text(json.dumps({
            'entry_value_usd': 100, 'lifetime_hours': 24, 'fee_yield_pct_per_day': 2.0,
            'active_time_pct': 95, 'econ_oor_time_pct': 1, 'first_seen_ms': 0, 'last_seen_ms': self.hour,
        }) + '\n')
        out = self.root / 'research/rubric_report.json'
        import sys
        from unittest.mock import patch
        argv = ['rubric_report.py', '--ledger', str(p['ledger']), '--equity', str(p['equity']),
                '--grades', str(p['grades']), '--registry', str(p['registry']),
                '--triggers', str(p['triggers']), '--decisions', str(p['decisions']),
                '--lesson-lint', str(p['lesson_lint']),
                '--out', str(out)]
        with patch.object(sys, 'argv', argv):
            self.assertEqual(rr.main(), 0)
        self.assertTrue(out.exists())
        written = json.loads(out.read_text())
        self.assertIn('tier1', written)
        self.assertIn('generated_at_ms', written)


if __name__ == '__main__':
    unittest.main()
