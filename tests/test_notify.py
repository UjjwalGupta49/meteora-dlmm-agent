import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import scripts.notify as notify


class NotifyTests(unittest.TestCase):
    def test_dry_run_includes_severity_and_incident_id(self):
        argv = [
            'notify.py',
            '--event',
            'test',
            '--message',
            'test',
            '--severity',
            'P2',
            '--incident-id',
            'INC-test',
            '--dry-run',
        ]
        out = io.StringIO()
        with patch.object(notify, 'env_value', return_value='configured'), patch.object(
            sys, 'argv', argv
        ), redirect_stdout(out):
            self.assertEqual(notify.main(), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload['event'], 'test')
        self.assertEqual(payload['severity'], 'P2')
        self.assertEqual(payload['incident_id'], 'INC-test')
        self.assertEqual(payload['reason'], 'dry_run')
        self.assertFalse(payload['sent'])


if __name__ == '__main__':
    unittest.main()
