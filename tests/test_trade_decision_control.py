import importlib.util
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'trader_market_watch',
    ROOT / 'deploy/hermes/profiles/meteoratrader/scripts/market_watch.py',
)
mw = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mw)


class TradeDecisionControlTests(unittest.TestCase):
    def test_missing_control_does_not_call_popen(self):
        with tempfile.TemporaryDirectory() as td:
            control = Path(td) / 'trade_decision_control.json'
            trigger_log = Path(td) / 'triggers.jsonl'
            with mock.patch.object(mw, 'TRADE_DECISION_CONTROL', control), \
                 mock.patch.object(mw, 'TRIGGER_LOG', trigger_log), \
                 mock.patch.object(mw.subprocess, 'Popen') as popen:
                mw.schedule_trade_decision(['invalidation_breach'])
            popen.assert_not_called()
            rows = trigger_log.read_text().strip().splitlines()
            self.assertEqual(len(rows), 1)
            row = json.loads(rows[0])
            self.assertEqual(row['event'], 'trade_decision_trigger_suppressed_control_disabled')

    def test_enabled_true_calls_popen_once(self):
        with tempfile.TemporaryDirectory() as td:
            control = Path(td) / 'trade_decision_control.json'
            control.write_text(json.dumps({'enabled': True}))
            trigger_log = Path(td) / 'triggers.jsonl'
            with mock.patch.object(mw, 'TRADE_DECISION_CONTROL', control), \
                 mock.patch.object(mw, 'TRIGGER_LOG', trigger_log), \
                 mock.patch.object(mw, 'TRIGGER_LOCK', Path(td) / 'lock'), \
                 mock.patch.object(mw, 'RUNNER_LOG', Path(td) / 'runner.log'), \
                 mock.patch.object(mw.subprocess, 'Popen') as popen:
                mw.schedule_trade_decision(['flat_entry_review'])
            popen.assert_called_once()

    def test_malformed_control_does_not_call_popen(self):
        with tempfile.TemporaryDirectory() as td:
            control = Path(td) / 'trade_decision_control.json'
            control.write_text('{nope')
            trigger_log = Path(td) / 'triggers.jsonl'
            with mock.patch.object(mw, 'TRADE_DECISION_CONTROL', control), \
                 mock.patch.object(mw, 'TRIGGER_LOG', trigger_log), \
                 mock.patch.object(mw.subprocess, 'Popen') as popen:
                mw.schedule_trade_decision(['strategy_recommendation'])
            popen.assert_not_called()
            row = json.loads(trigger_log.read_text().strip())
            self.assertEqual(row['event'], 'trade_decision_trigger_suppressed_control_disabled')

    def test_enabled_string_true_does_not_call_popen(self):
        with tempfile.TemporaryDirectory() as td:
            control = Path(td) / 'trade_decision_control.json'
            control.write_text(json.dumps({'enabled': 'true'}))
            with mock.patch.object(mw, 'TRADE_DECISION_CONTROL', control), \
                 mock.patch.object(mw, 'TRIGGER_LOG', Path(td) / 'triggers.jsonl'), \
                 mock.patch.object(mw.subprocess, 'Popen') as popen:
                mw.schedule_trade_decision(['invalidation_breach'])
            popen.assert_not_called()


class LearningTargetHealthTests(unittest.TestCase):
    HEALTHY_TARGETS = (
        ('meteorareflect', '80091d901ebe'),
        ('meteoralab', '47ea55e6c27b'),
        ('meteoraresearch', '8e9c111efdb3'),
    )

    def setUp(self):
        self.runner = mock.Mock()

    def write_jobs(self, root: Path, profile: str, jobs: list[dict]) -> None:
        path = root / profile / 'cron'
        path.mkdir(parents=True, exist_ok=True)
        (path / 'jobs.json').write_text(json.dumps({'jobs': jobs}))

    def write_healthy_targets(self, root: Path, *, last_run_at: str | None = None) -> None:
        fresh_run = last_run_at or datetime.now(timezone.utc).isoformat()
        for profile, job_id in self.HEALTHY_TARGETS:
            self.write_jobs(root, profile, [{
                'id': job_id,
                'last_status': 'ok',
                'last_run_at': fresh_run,
                'state': 'scheduled',
            }])

    def test_overdue_successful_run_notifies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stale = (datetime.now(timezone.utc) - timedelta(hours=7)).isoformat()
            self.write_healthy_targets(root)
            self.write_jobs(root, 'meteorareflect', [{
                'id': '80091d901ebe',
                'last_status': 'ok',
                'last_run_at': stale,
                'state': 'scheduled',
            }])
            result = mw.check_learning_target_jobs(jobs_root=root, notify_fn=self.runner)
            self.assertEqual(result['incidents'], 1)
            event = self.runner.call_args[0][0]
            self.assertEqual(event, 'learning_target_overdue')

    def test_stale_claim_notifies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stale_claim = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
            fresh_run = datetime.now(timezone.utc).isoformat()
            for profile, job_id in self.HEALTHY_TARGETS:
                self.write_jobs(root, profile, [{
                    'id': job_id,
                    'last_status': 'ok',
                    'last_run_at': fresh_run,
                    'state': 'scheduled',
                    'fire_claim': {'at': stale_claim},
                }])
            result = mw.check_learning_target_jobs(jobs_root=root, notify_fn=self.runner)
            self.assertEqual(result['incidents'], 3)
            events = {call[0][0] for call in self.runner.call_args_list}
            self.assertEqual(events, {'learning_stale_claim'})

    def test_stale_claim_while_running_notifies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stale_claim = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
            fresh_run = datetime.now(timezone.utc).isoformat()
            self.write_healthy_targets(root, last_run_at=fresh_run)
            self.write_jobs(root, 'meteoraresearch', [{
                'id': '8e9c111efdb3',
                'last_status': 'ok',
                'last_run_at': fresh_run,
                'state': 'running',
                'fire_claim': {'at': stale_claim},
            }])
            result = mw.check_learning_target_jobs(jobs_root=root, notify_fn=self.runner)
            self.assertEqual(result['incidents'], 1)
            event, message, dedupe_key, _min_interval = self.runner.call_args[0]
            self.assertEqual(event, 'learning_stale_claim')
            self.assertIn('meteoraresearch/8e9c111efdb3', message)
            self.assertEqual(dedupe_key, 'learning_stale_claim:meteoraresearch:8e9c111efdb3')

    def test_research_overdue_notifies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            stale = (datetime.now(timezone.utc) - timedelta(hours=9)).isoformat()
            self.write_healthy_targets(root)
            self.write_jobs(root, 'meteoraresearch', [{
                'id': '8e9c111efdb3',
                'last_status': 'ok',
                'last_run_at': stale,
                'state': 'scheduled',
            }])
            result = mw.check_learning_target_jobs(jobs_root=root, notify_fn=self.runner)
            self.assertEqual(result['incidents'], 1)
            event, message, dedupe_key, _min_interval = self.runner.call_args[0]
            self.assertEqual(event, 'learning_target_overdue')
            self.assertIn('meteoraresearch/8e9c111efdb3', message)
            self.assertEqual(dedupe_key, 'learning_target_overdue:meteoraresearch:8e9c111efdb3')

    def test_error_status_notifies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fresh_run = datetime.now(timezone.utc).isoformat()
            self.write_healthy_targets(root, last_run_at=fresh_run)
            self.write_jobs(root, 'meteorareflect', [{
                'id': '80091d901ebe',
                'last_status': 'error',
                'last_error': 'reflection wrapper boom',
                'last_run_at': fresh_run,
                'state': 'scheduled',
            }])
            result = mw.check_learning_target_jobs(jobs_root=root, notify_fn=self.runner)
            self.assertEqual(result['incidents'], 1)
            event, message, dedupe_key, _min_interval = self.runner.call_args[0]
            self.assertEqual(event, 'learning_target_error')
            self.assertIn('meteorareflect/80091d901ebe: reflection wrapper boom', message)
            self.assertEqual(dedupe_key, 'learning_target_error:meteorareflect:80091d901ebe')

    def test_missing_job_notifies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self.write_healthy_targets(root)
            self.write_jobs(root, 'meteorareflect', [{'id': 'other', 'last_status': 'ok'}])
            result = mw.check_learning_target_jobs(jobs_root=root, notify_fn=self.runner)
            self.assertEqual(result['incidents'], 1)
            self.assertEqual(self.runner.call_args[0][0], 'learning_target_missing')


if __name__ == '__main__':
    unittest.main()
