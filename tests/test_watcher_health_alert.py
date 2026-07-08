import json
import tempfile
import unittest
from pathlib import Path

import scripts.watcher_health_alert as wh


class Runner:
    def __init__(self):
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))


class WatcherHealthAlertTests(unittest.TestCase):
    def jobs_path(self, jobs):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / 'jobs.json'
        path.write_text(json.dumps(jobs))
        return path

    def test_error_status_notifies_with_job_name(self):
        runner = Runner()
        path = self.jobs_path({'jobs': [{'name': 'meteora-market-watch', 'last_status': 'error', 'last_error': 'boom'}, {'name': 'meteora-trade-decision', 'last_status': 'ok'}]})
        result = wh.check_watcher_health(jobs_path=path, runner=runner)
        self.assertEqual(result['notified'], 1)
        cmd = runner.calls[0][0]
        self.assertIn('watcher_job_error', cmd)
        self.assertIn('meteora-market-watch: boom', cmd)
        self.assertIn('watcher_job_error:meteora-market-watch', cmd)

    def test_ok_status_does_not_notify(self):
        runner = Runner()
        path = self.jobs_path({'jobs': [{'name': 'meteora-market-watch', 'last_status': 'ok', 'last_error': 'old'}, {'name': 'meteora-trade-decision', 'last_status': 'ok'}]})
        result = wh.check_watcher_health(jobs_path=path, runner=runner)
        self.assertEqual(result['notified'], 0)
        self.assertEqual(runner.calls, [])

    def test_missing_file_notifies_unreadable(self):
        runner = Runner()
        result = wh.check_watcher_health(jobs_path=Path('/tmp/does-not-exist-watcher-health.json'), runner=runner)
        self.assertFalse(result['ok'])
        self.assertEqual(result['error'], 'FileNotFoundError')
        self.assertEqual(len(runner.calls), 1)
        self.assertIn('watcher_health_unreadable', runner.calls[0][0])

    def test_two_error_jobs_use_distinct_dedupe_keys(self):
        runner = Runner()
        path = self.jobs_path({
            'jobs': [
                {'name': 'meteora-market-watch', 'last_status': 'error', 'last_error': 'watch failed'},
                {'name': 'meteora-trade-decision', 'last_status': 'error', 'last_error': 'decision failed'},
            ]
        })
        result = wh.check_watcher_health(jobs_path=path, runner=runner)
        self.assertEqual(result['notified'], 2)
        dedupe_keys = [call[0][call[0].index('--dedupe-key') + 1] for call in runner.calls]
        self.assertEqual(
            dedupe_keys,
            ['watcher_job_error:meteora-market-watch', 'watcher_job_error:meteora-trade-decision'],
        )

    def test_malformed_json_notifies_unreadable(self):
        runner = Runner()
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / 'jobs.json'
        path.write_text('{nope')
        result = wh.check_watcher_health(jobs_path=path, runner=runner)
        self.assertFalse(result['ok'])
        self.assertEqual(result['error'], 'JSONDecodeError')
        self.assertEqual(len(runner.calls), 1)
        self.assertIn('watcher_health_unreadable', runner.calls[0][0])


    def test_missing_watched_job_alerts(self):
        runner = Runner()
        path = self.jobs_path({'jobs': [{'name': 'meteora-market-watch', 'last_status': 'ok'}]})
        result = wh.check_watcher_health(jobs_path=path, runner=runner)
        self.assertIn('meteora-trade-decision', result['error_jobs'])
        cmd = runner.calls[0][0]
        self.assertIn('watcher_job_missing', cmd)
        self.assertIn('watcher_job_missing:meteora-trade-decision', cmd)


if __name__ == '__main__':
    unittest.main()
