"""Tests for scripts/fee_console.py."""
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

import scripts.fee_console as fc


class FeeConsoleHelperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / 'state').mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def write_positions(self, rows):
        (self.root / 'state/open_positions.json').write_text(json.dumps(rows))

    def write_incidents(self, rows):
        (self.root / 'state/incidents.json').write_text(json.dumps({'incidents': rows}))

    def test_summary_arithmetic(self):
        self.write_positions([
            {
                'pool': 'POOL-A',
                'position': 'POS-1',
                'value_usd': 200.0,
                'claimable_fee_usd': 3.5,
                'position_fee_velocity_usd_per_hour': 0.5,
                'active_liquidity_in_range': True,
            },
            {
                'pool': 'POOL-B',
                'position': 'POS-2',
                'value_usd': 100.0,
                'claimable_fee_usd': 1.0,
                'position_fee_velocity_usd_per_hour': 0.25,
                'active_liquidity_in_range': True,
            },
        ])
        summary = fc.build_summary(self.root)
        self.assertEqual(summary['capital_working_usd'], 300.0)
        self.assertEqual(summary['unclaimed_fees_usd'], 4.5)
        self.assertEqual(summary['estimated_daily_fee_velocity_usd'], 18.0)
        self.assertEqual(summary['position_count'], 2)
        self.assertEqual(summary['active_position_count'], 2)
        self.assertEqual(summary['portfolio_status'], 'Earning actively')

    def test_unavailable_position_data_when_missing_or_malformed(self):
        summary = fc.build_summary(self.root)
        self.assertFalse(summary['position_data_available'])
        self.assertIsNone(summary['capital_working_usd'])
        self.assertIsNone(summary['unclaimed_fees_usd'])
        self.assertIsNone(summary['estimated_daily_fee_velocity_usd'])
        self.assertEqual(summary['position_count'], 0)
        self.assertIsNone(summary['active_position_count'])
        self.assertEqual(summary['portfolio_status'], 'Unavailable')
        self.assertIsNone(summary['as_of_ms'])
        self.assertEqual(summary['positions'], [])
        self.assertEqual(summary['fee_scenarios'], [])
        self.assertEqual(summary['incidents'], [])

        (self.root / 'state/open_positions.json').write_text('not-json')
        (self.root / 'state/latest_market_packet.json').write_text('[]')
        (self.root / 'state/incidents.json').write_text('{bad')
        summary = fc.build_summary(self.root)
        self.assertFalse(summary['position_data_available'])
        self.assertIsNone(summary['active_position_count'])
        self.assertEqual(summary['portfolio_status'], 'Unavailable')
        self.assertIsNone(summary['as_of_ms'])
        self.assertEqual(summary['incidents'], [])

        (self.root / 'state/open_positions.json').write_text('{}')
        summary = fc.build_summary(self.root)
        self.assertFalse(summary['position_data_available'])
        self.assertEqual(summary['portfolio_status'], 'Unavailable')

    def test_valid_empty_positions_show_zero_state(self):
        self.write_positions([])
        summary = fc.build_summary(self.root)
        self.assertTrue(summary['position_data_available'])
        self.assertEqual(summary['capital_working_usd'], 0.0)
        self.assertEqual(summary['unclaimed_fees_usd'], 0.0)
        self.assertEqual(summary['estimated_daily_fee_velocity_usd'], 0.0)
        self.assertEqual(summary['position_count'], 0)
        self.assertEqual(summary['active_position_count'], 0)
        self.assertEqual(summary['portfolio_status'], 'No active positions')
        self.assertEqual(summary['positions'], [])
        self.assertEqual(len(summary['fee_scenarios']), 4)

        html_page = fc.render_index_page(summary)
        self.assertIn('No active positions', html_page)
        self.assertNotIn('Position data unavailable', html_page)

    def test_format_ms_none_is_unavailable(self):
        self.assertEqual(fc.format_ms(None), 'Unavailable')

    def test_format_ms_renders_utc_timestamp(self):
        self.assertEqual(fc.format_ms(1_735_689_600_000), '2025-01-01 00:00 UTC')

    def test_safe_number_rejects_nan(self):
        self.assertIsNone(fc.safe_number(float('nan')))
        self.write_positions([
            {
                'pool': 'POOL-A',
                'position': 'POS-1',
                'value_usd': float('nan'),
                'claimable_fee_usd': 1.0,
                'position_fee_velocity_usd_per_hour': 0.0,
                'active_liquidity_in_range': True,
            },
        ])
        summary = fc.build_summary(self.root)
        self.assertEqual(summary['capital_working_usd'], 0.0)
        self.assertEqual(summary['positions'][0]['value_usd'], 0.0)
        json.dumps(summary)

    def test_portfolio_status_needs_review_when_not_all_active(self):
        self.write_positions([
            {
                'pool': 'POOL-A',
                'position': 'POS-1',
                'value_usd': 50.0,
                'claimable_fee_usd': 0.0,
                'position_fee_velocity_usd_per_hour': 0.1,
                'active_liquidity_in_range': True,
            },
            {
                'pool': 'POOL-B',
                'position': 'POS-2',
                'value_usd': 50.0,
                'claimable_fee_usd': 0.0,
                'position_fee_velocity_usd_per_hour': 0.0,
                'active_liquidity_in_range': False,
            },
        ])
        summary = fc.build_summary(self.root)
        self.assertEqual(summary['position_count'], 2)
        self.assertEqual(summary['active_position_count'], 1)
        self.assertEqual(summary['portfolio_status'], 'Needs review')
        statuses = {row['position']: row['status'] for row in summary['positions']}
        self.assertEqual(statuses['POS-1'], 'Earning actively')
        self.assertEqual(statuses['POS-2'], 'Needs review')

    def test_open_incidents_only(self):
        self.write_incidents([
            {
                'id': 'INC-open',
                'severity': 'P1',
                'event': 'watcher_job_error',
                'message': 'safe summary',
                'status': 'open',
                'occurrence_count': 2,
                'last_seen_at_ms': 2_000,
            },
            {
                'id': 'INC-closed',
                'severity': 'P2',
                'event': 'resolved',
                'message': 'old issue',
                'status': 'closed',
                'occurrence_count': 1,
                'last_seen_at_ms': 1_000,
            },
        ])
        summary = fc.build_summary(self.root)
        self.assertEqual(len(summary['incidents']), 1)
        self.assertEqual(summary['incidents'][0]['id'], 'INC-open')

    def test_disclaimer_rendered_in_html(self):
        html_page = fc.render_index_page(fc.build_summary(self.root))
        self.assertIn(fc.FEE_SCENARIO_DISCLAIMER, html_page)
        self.assertIn('Illustrative fee scenarios', html_page)
        self.assertIn('(estimated)', html_page)

    def test_unavailable_position_data_rendered_in_html(self):
        summary = fc.build_summary(self.root)
        html_page = fc.render_index_page(summary)
        self.assertIn('Position data unavailable', html_page)
        self.assertNotIn('No active positions', html_page)

    def test_fee_scenarios_use_working_capital(self):
        self.write_positions([
            {
                'pool': 'POOL-A',
                'position': 'POS-1',
                'value_usd': 1000.0,
                'claimable_fee_usd': 0.0,
                'position_fee_velocity_usd_per_hour': 0.0,
                'active_liquidity_in_range': True,
            },
        ])
        summary = fc.build_summary(self.root)
        self.assertEqual(len(summary['fee_scenarios']), 4)
        first = summary['fee_scenarios'][0]
        self.assertEqual(first['starting_capital_usd'], 1000.0)
        self.assertEqual(first['daily_rate_label'], '0.7%')


class FeeConsoleHttpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / 'state').mkdir()
        (self.root / 'state/open_positions.json').write_text('[]')
        self.host = '127.0.0.1'
        self.port = 0
        self.server = ThreadingHTTPServer((self.host, 0), fc.make_handler(self.root))
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.temp.cleanup()

    def request(self, path: str):
        conn = HTTPConnection(self.host, self.port, timeout=5)
        conn.request('GET', path)
        response = conn.getresponse()
        body = response.read()
        conn.close()
        return response, body

    def test_api_summary_json(self):
        response, body = self.request('/api/summary')
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader('Content-Type'), 'application/json')
        payload = json.loads(body.decode('utf-8'))
        self.assertTrue(payload['position_data_available'])
        self.assertEqual(payload['capital_working_usd'], 0.0)
        self.assertIn('fee_scenario_disclaimer', payload)

    def test_open_incident_detail_page(self):
        (self.root / 'state/incidents.json').write_text(json.dumps({
            'incidents': [
                {
                    'id': 'INC-open',
                    'severity': 'P1',
                    'event': 'watcher_job_error',
                    'message': 'safe summary',
                    'status': 'open',
                    'occurrence_count': 2,
                    'last_seen_at_ms': 2_000,
                },
            ],
        }))
        response, body = self.request('/incidents/INC-open')
        self.assertEqual(response.status, 200)
        self.assertEqual(response.getheader('Content-Type'), 'text/html; charset=utf-8')
        html_page = body.decode('utf-8')
        self.assertIn('safe summary', html_page)
        self.assertIn('INC-open', html_page)

    def test_unknown_incident_returns_404(self):
        response, body = self.request('/incidents/INC-missing')
        self.assertEqual(response.status, 404)
        self.assertEqual(body, b'Not found')


if __name__ == '__main__':
    unittest.main()
