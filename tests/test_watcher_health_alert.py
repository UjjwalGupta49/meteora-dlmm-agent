import json
import tempfile
import unittest
from pathlib import Path

import scripts.incidents as incidents
import scripts.watcher_health_alert as wh


class Runner:
    def __init__(self):
        self.calls = []

    def __call__(self, args, **kwargs):
        self.calls.append((args, kwargs))


class WatcherHealthAlertTests(unittest.TestCase):
    def setup_root(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        return Path(td.name)

    def jobs_path(self, jobs):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / 'jobs.json'
        path.write_text(json.dumps(jobs))
        return path

    def test_error_status_uses_safe_message_for_incident_and_notify(self):
        runner = Runner()
        incidents_root = self.setup_root()
        raw_error = 'secret-api-key-rotated-abc123'
        safe_message = 'meteora-market-watch: job status is error'
        path = self.jobs_path({
            'jobs': [
                {
                    'name': 'meteora-market-watch',
                    'last_status': 'error',
                    'last_error': raw_error,
                },
                {'name': 'meteora-trade-decision', 'last_status': 'ok'},
            ]
        })
        result = wh.check_watcher_health(jobs_path=path, runner=runner, incidents_root=incidents_root)
        self.assertEqual(result['notified'], 1)
        store = json.loads(incidents.incidents_path(incidents_root).read_text())
        incident_message = store['incidents'][0]['message']
        self.assertEqual(incident_message, safe_message)
        self.assertNotIn(raw_error, incident_message)
        cmd = runner.calls[0][0]
        notify_message = cmd[cmd.index('--message') + 1]
        self.assertEqual(notify_message, safe_message)
        self.assertNotIn(raw_error, notify_message)
        self.assertIn('watcher_job_error', cmd)
        self.assertIn('watcher_job_error:meteora-market-watch', cmd)
        self.assertIn('--severity', cmd)
        self.assertIn('P1', cmd)
        self.assertIn('--incident-id', cmd)
        incident_id = cmd[cmd.index('--incident-id') + 1]
        self.assertTrue(incident_id.startswith('INC-'))

    def test_ok_status_does_not_notify(self):
        runner = Runner()
        incidents_root = self.setup_root()
        path = self.jobs_path({'jobs': [{'name': 'meteora-market-watch', 'last_status': 'ok', 'last_error': 'old'}, {'name': 'meteora-trade-decision', 'last_status': 'ok'}]})
        result = wh.check_watcher_health(jobs_path=path, runner=runner, incidents_root=incidents_root)
        self.assertEqual(result['notified'], 0)
        self.assertEqual(runner.calls, [])

    def test_missing_file_notifies_unreadable(self):
        runner = Runner()
        incidents_root = self.setup_root()
        result = wh.check_watcher_health(jobs_path=Path('/tmp/does-not-exist-watcher-health.json'), runner=runner, incidents_root=incidents_root)
        self.assertFalse(result['ok'])
        self.assertEqual(result['error'], 'FileNotFoundError')
        self.assertEqual(len(runner.calls), 1)
        self.assertIn('watcher_health_unreadable', runner.calls[0][0])
        self.assertIn('--severity', runner.calls[0][0])
        self.assertIn('--incident-id', runner.calls[0][0])

    def test_two_error_jobs_use_distinct_dedupe_keys(self):
        runner = Runner()
        incidents_root = self.setup_root()
        raw_watch_error = 'watch failed: secret-token-xyz'
        raw_decision_error = 'decision failed: bearer-abc123'
        path = self.jobs_path({
            'jobs': [
                {'name': 'meteora-market-watch', 'last_status': 'error', 'last_error': raw_watch_error},
                {'name': 'meteora-trade-decision', 'last_status': 'error', 'last_error': raw_decision_error},
            ]
        })
        result = wh.check_watcher_health(jobs_path=path, runner=runner, incidents_root=incidents_root)
        self.assertEqual(result['notified'], 2)
        dedupe_keys = [call[0][call[0].index('--dedupe-key') + 1] for call in runner.calls]
        self.assertEqual(
            dedupe_keys,
            ['watcher_job_error:meteora-market-watch', 'watcher_job_error:meteora-trade-decision'],
        )
        notify_messages = [call[0][call[0].index('--message') + 1] for call in runner.calls]
        self.assertEqual(
            notify_messages,
            [
                'meteora-market-watch: job status is error',
                'meteora-trade-decision: job status is error',
            ],
        )
        for raw_error in (raw_watch_error, raw_decision_error):
            for notify_message in notify_messages:
                self.assertNotIn(raw_error, notify_message)
        incident_ids = [call[0][call[0].index('--incident-id') + 1] for call in runner.calls]
        self.assertEqual(len(set(incident_ids)), 2)

    def test_malformed_json_notifies_unreadable(self):
        runner = Runner()
        incidents_root = self.setup_root()
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / 'jobs.json'
        path.write_text('{nope')
        result = wh.check_watcher_health(jobs_path=path, runner=runner, incidents_root=incidents_root)
        self.assertFalse(result['ok'])
        self.assertEqual(result['error'], 'JSONDecodeError')
        self.assertEqual(len(runner.calls), 1)
        self.assertIn('watcher_health_unreadable', runner.calls[0][0])


    def test_missing_watched_job_alerts(self):
        runner = Runner()
        incidents_root = self.setup_root()
        path = self.jobs_path({'jobs': [{'name': 'meteora-market-watch', 'last_status': 'ok'}]})
        result = wh.check_watcher_health(jobs_path=path, runner=runner, incidents_root=incidents_root)
        self.assertIn('meteora-trade-decision', result['error_jobs'])
        cmd = runner.calls[0][0]
        self.assertIn('watcher_job_missing', cmd)
        self.assertIn('watcher_job_missing:meteora-trade-decision', cmd)
        self.assertIn('--severity', cmd)
        self.assertIn('P1', cmd)


if __name__ == '__main__':
    unittest.main()
