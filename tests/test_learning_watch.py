import importlib.util
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'learning_watch',
    ROOT / 'deploy/hermes/profiles/shared/learning_watch.py',
)
lw = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lw)


class LearningWatchInFlightTests(unittest.TestCase):
    def test_stale_running_claim_is_not_in_flight(self):
        stale_at = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
        job = {
            'state': 'running',
            'fire_claim': {'at': stale_at},
        }
        self.assertFalse(lw.is_in_flight(job))

    def test_fresh_claim_is_in_flight(self):
        fresh_at = (datetime.now(timezone.utc) - timedelta(seconds=30)).isoformat()
        job = {'state': 'scheduled', 'fire_claim': {'at': fresh_at}}
        self.assertTrue(lw.is_in_flight(job))

    def test_stale_claim_is_not_in_flight(self):
        stale_at = (datetime.now(timezone.utc) - timedelta(hours=10)).isoformat()
        job = {'state': 'scheduled', 'fire_claim': {'at': stale_at}}
        self.assertFalse(lw.is_in_flight(job))

    def test_malformed_claim_is_not_in_flight(self):
        job = {'state': 'scheduled', 'fire_claim': {'when': '2026-07-07T00:00:00+00:00'}}
        self.assertFalse(lw.is_in_flight(job))

    def test_incomplete_claim_is_not_in_flight(self):
        job = {'state': 'scheduled', 'fire_claim': {}}
        self.assertFalse(lw.is_in_flight(job))

    def test_no_claim_not_running_is_not_in_flight(self):
        job = {'state': 'scheduled', 'fire_claim': None}
        self.assertFalse(lw.is_in_flight(job))

    def test_running_without_parseable_claim_is_in_flight(self):
        job = {'state': 'running', 'fire_claim': None}
        self.assertTrue(lw.is_in_flight(job))


if __name__ == '__main__':
    unittest.main()
