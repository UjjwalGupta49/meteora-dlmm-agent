#!/usr/bin/env python3
"""Read-only fee-first demo console (stdlib only)."""
from __future__ import annotations

import argparse
import html
import json
import math
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

try:
    from sim.fee_scenarios import fee_scenario
except ModuleNotFoundError:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from sim.fee_scenarios import fee_scenario

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_HOST = '127.0.0.1'
DEFAULT_PORT = 8790

FEE_SCENARIO_DISCLAIMER = (
    'Actual fees vary with market activity, active time, range position, '
    'liquidity competition, price movement, costs, and taxes; this is not a guarantee.'
)

SCENARIO_RATES = (
    (0.007, '0.7%'),
    (0.01, '1.0%'),
)
SCENARIO_HORIZONS = (7, 30)


def safe_number(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if math.isfinite(number) else None
    return None


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except Exception:
        return default


def position_status(active_liquidity_in_range) -> str:
    if active_liquidity_in_range is True:
        return 'Earning actively'
    if active_liquidity_in_range is False:
        return 'Needs review'
    return 'Unavailable'


def portfolio_status(positions: list[dict]) -> str:
    if not positions:
        return 'No active positions'
    if all(row.get('status') == 'Earning actively' for row in positions):
        return 'Earning actively'
    return 'Needs review'


def parse_position(row) -> dict | None:
    if not isinstance(row, dict):
        return None
    pool = row.get('pool')
    position = row.get('position')
    if not isinstance(pool, str) or not pool.strip():
        pool = 'Unavailable'
    if not isinstance(position, str) or not position.strip():
        position = 'Unavailable'
    active = row.get('active_liquidity_in_range')
    if active is not None and not isinstance(active, bool):
        active = None
    return {
        'pool': pool,
        'position': position,
        'value_usd': safe_number(row.get('value_usd')) or 0.0,
        'claimable_fee_usd': safe_number(row.get('claimable_fee_usd')) or 0.0,
        'fee_velocity_usd_per_hour': safe_number(row.get('position_fee_velocity_usd_per_hour')) or 0.0,
        'active_liquidity_in_range': active,
        'status': position_status(active),
    }


def read_open_positions(root: Path) -> list[dict] | None:
    path = root / 'state/open_positions.json'
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text())
    except Exception:
        return None
    if not isinstance(raw, list):
        return None
    positions = []
    for row in raw:
        parsed = parse_position(row)
        if parsed is not None:
            positions.append(parsed)
    return positions


def read_as_of_ms(root: Path) -> int | None:
    packet = load_json(root / 'state/latest_market_packet.json', {})
    if not isinstance(packet, dict):
        return None
    ts = packet.get('ts_ms')
    return ts if isinstance(ts, int) else None


def sanitize_incident(row) -> dict | None:
    if not isinstance(row, dict):
        return None
    incident_id = row.get('id')
    if not isinstance(incident_id, str) or not incident_id.strip():
        return None
    severity = row.get('severity')
    message = row.get('message')
    if not isinstance(severity, str):
        severity = 'Unavailable'
    if not isinstance(message, str):
        message = 'Unavailable'
    count = row.get('occurrence_count')
    last_seen = row.get('last_seen_at_ms')
    return {
        'id': incident_id,
        'severity': severity,
        'message': message[:500],
        'occurrence_count': int(count) if isinstance(count, int) and count >= 0 else 0,
        'last_seen_at_ms': last_seen if isinstance(last_seen, int) else None,
        'status': row.get('status') if isinstance(row.get('status'), str) else 'unknown',
        'event': row.get('event') if isinstance(row.get('event'), str) else 'Unavailable',
        'opened_at_ms': row.get('opened_at_ms') if isinstance(row.get('opened_at_ms'), int) else None,
    }


def read_incidents(root: Path) -> list[dict]:
    store = load_json(root / 'state/incidents.json', {'incidents': []})
    rows = store.get('incidents') if isinstance(store, dict) else []
    if not isinstance(rows, list):
        return []
    incidents = []
    for row in rows:
        parsed = sanitize_incident(row)
        if parsed is not None:
            incidents.append(parsed)
    return incidents


def open_incidents(incidents: list[dict]) -> list[dict]:
    return [row for row in incidents if row.get('status') == 'open']


def find_incident(incidents: list[dict], incident_id: str) -> dict | None:
    for row in incidents:
        if row.get('id') == incident_id:
            return row
    return None


def build_fee_scenarios(capital_usd: float) -> list[dict]:
    scenarios = []
    capital = max(float(capital_usd), 0.0)
    for rate, label in SCENARIO_RATES:
        for days in SCENARIO_HORIZONS:
            simple = fee_scenario(capital, rate, days, reinvest_fees=False)
            scenarios.append({
                'daily_rate_label': label,
                'days': days,
                'starting_capital_usd': simple['starting_capital_usd'],
                'daily_fee_estimate_usd': simple['daily_fee_estimate_usd'],
                'simple_fee_estimate_usd': simple['simple_fee_estimate_usd'],
                'ending_capital_usd': simple['ending_capital_usd'],
            })
    return scenarios


def build_summary(root: Path) -> dict:
    positions = read_open_positions(root)
    position_data_available = positions is not None
    if not position_data_available:
        return {
            'position_data_available': False,
            'capital_working_usd': None,
            'unclaimed_fees_usd': None,
            'estimated_daily_fee_velocity_usd': None,
            'position_count': 0,
            'active_position_count': None,
            'portfolio_status': 'Unavailable',
            'as_of_ms': read_as_of_ms(root),
            'positions': [],
            'fee_scenarios': [],
            'fee_scenario_disclaimer': FEE_SCENARIO_DISCLAIMER,
            'incidents': open_incidents(read_incidents(root)),
        }
    capital_working = round(sum(row['value_usd'] for row in positions), 2)
    unclaimed_fees = round(sum(row['claimable_fee_usd'] for row in positions), 2)
    hourly_velocity = sum(row['fee_velocity_usd_per_hour'] for row in positions)
    estimated_daily = round(hourly_velocity * 24.0, 2)
    active_position_count = sum(
        1 for row in positions if row.get('active_liquidity_in_range') is True
    )
    return {
        'position_data_available': True,
        'capital_working_usd': capital_working,
        'unclaimed_fees_usd': unclaimed_fees,
        'estimated_daily_fee_velocity_usd': estimated_daily,
        'position_count': len(positions),
        'active_position_count': active_position_count,
        'portfolio_status': portfolio_status(positions),
        'as_of_ms': read_as_of_ms(root),
        'positions': positions,
        'fee_scenarios': build_fee_scenarios(capital_working),
        'fee_scenario_disclaimer': FEE_SCENARIO_DISCLAIMER,
        'incidents': open_incidents(read_incidents(root)),
    }


def format_usd(value: float | None) -> str:
    if value is None:
        return 'Unavailable'
    return f'${value:,.2f}'


def format_ms(value: int | None) -> str:
    if value is None:
        return 'Unavailable'
    dt = datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    return dt.strftime('%Y-%m-%d %H:%M UTC')


def render_index_page(summary: dict) -> str:
    esc = html.escape
    rows = []
    for pos in summary['positions']:
        rows.append(
            '<tr>'
            f'<td>{esc(pos["pool"])}</td>'
            f'<td>{esc(pos["position"])}</td>'
            f'<td>{esc(format_usd(pos["value_usd"]))}</td>'
            f'<td>{esc(format_usd(pos["claimable_fee_usd"]))}</td>'
            f'<td>{esc(format_usd(pos["fee_velocity_usd_per_hour"]))}/hr</td>'
            f'<td>{esc(pos["status"])}</td>'
            '</tr>'
        )
    if not summary.get('position_data_available', True):
        positions_table = '<tr><td colspan="6">Position data unavailable</td></tr>'
    elif rows:
        positions_table = '\n'.join(rows)
    else:
        positions_table = '<tr><td colspan="6">No active positions</td></tr>'

    scenario_cards = []
    for scenario in summary['fee_scenarios']:
        scenario_cards.append(
            '<div class="scenario-card">'
            f'<strong>{esc(scenario["daily_rate_label"])} daily · {scenario["days"]} days</strong>'
            f'<div>Estimated fees: {esc(format_usd(scenario["simple_fee_estimate_usd"]))}</div>'
            f'<div>Capital plus illustrative fees: {esc(format_usd(scenario["ending_capital_usd"]))}</div>'
            '</div>'
        )

    incident_rows = []
    for incident in summary['incidents']:
        incident_rows.append(
            '<tr>'
            f'<td>{esc(incident["severity"])}</td>'
            f'<td><a href="/incidents/{esc(incident["id"])}">{esc(incident["id"])}</a></td>'
            f'<td>{esc(incident["message"])}</td>'
            f'<td>{esc(str(incident["occurrence_count"]))}</td>'
            f'<td>{esc(format_ms(incident["last_seen_at_ms"]))}</td>'
            '</tr>'
        )
    incidents_table = '\n'.join(incident_rows) if incident_rows else (
        '<tr><td colspan="5">No open incidents</td></tr>'
    )

    as_of = format_ms(summary['as_of_ms'])

    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Meteora Fee Console</title>
  <style>
    :root {{ color-scheme: light dark; font-family: system-ui, sans-serif; }}
    body {{ margin: 0 auto; max-width: 960px; padding: 1.5rem; line-height: 1.5; }}
    h1, h2 {{ margin-bottom: 0.5rem; }}
    .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; margin: 1rem 0; }}
    .metric {{ border: 1px solid #8884; border-radius: 8px; padding: 1rem; }}
    .metric strong {{ display: block; font-size: 1.25rem; }}
    table {{ width: 100%; border-collapse: collapse; margin: 1rem 0; }}
    th, td {{ border-bottom: 1px solid #8884; padding: 0.5rem; text-align: left; vertical-align: top; }}
    .scenario-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.75rem; }}
    .scenario-card {{ border: 1px dashed #8886; border-radius: 8px; padding: 0.75rem; }}
    .disclaimer {{ font-size: 0.9rem; opacity: 0.85; margin-top: 0.75rem; }}
    .label-estimated {{ font-size: 0.85rem; opacity: 0.8; }}
  </style>
</head>
<body>
  <h1>Fee Console</h1>
  <p>Read-only local view of fee desk capital. As of: {esc(as_of)}</p>

  <div class="metrics">
    <div class="metric"><span>Capital working</span><strong>{esc(format_usd(summary["capital_working_usd"]))}</strong></div>
    <div class="metric"><span>Unclaimed fees</span><strong>{esc(format_usd(summary["unclaimed_fees_usd"]))}</strong></div>
    <div class="metric"><span>Estimated daily fee velocity <span class="label-estimated">(estimated)</span></span><strong>{esc(format_usd(summary["estimated_daily_fee_velocity_usd"]))}</strong></div>
    <div class="metric"><span>Active positions</span><strong>{esc('Unavailable' if summary["active_position_count"] is None else str(summary["active_position_count"]))}</strong><div>{esc(summary["portfolio_status"])}</div></div>
  </div>

  <h2>Positions</h2>
  <table>
    <thead><tr><th>Pool</th><th>Position</th><th>Liquidity</th><th>Unclaimed fees</th><th>Hourly fee velocity</th><th>Status</th></tr></thead>
    <tbody>{positions_table}</tbody>
  </table>

  <h2>Illustrative fee scenarios</h2>
  <p>Hypothetical projections from current working capital; not realized performance.</p>
  <div class="scenario-grid">{''.join(scenario_cards)}</div>
  <p class="disclaimer">{esc(summary["fee_scenario_disclaimer"])}</p>

  <h2>Open incidents</h2>
  <table>
    <thead><tr><th>Severity</th><th>ID</th><th>Summary</th><th>Count</th><th>Last seen</th></tr></thead>
    <tbody>{incidents_table}</tbody>
  </table>
</body>
</html>'''


def render_incident_page(incident: dict) -> str:
    esc = html.escape
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Incident {esc(incident["id"])}</title>
  <style>
    body {{ font-family: system-ui, sans-serif; max-width: 720px; margin: 2rem auto; padding: 0 1rem; }}
    a {{ color: inherit; }}
  </style>
</head>
<body>
  <p><a href="/">← Fee Console</a></p>
  <h1>{esc(incident["id"])}</h1>
  <p><strong>Severity:</strong> {esc(incident["severity"])}</p>
  <p><strong>Status:</strong> {esc(incident["status"])}</p>
  <p><strong>Event:</strong> {esc(incident["event"])}</p>
  <p><strong>Summary:</strong> {esc(incident["message"])}</p>
  <p><strong>Occurrences:</strong> {esc(str(incident["occurrence_count"]))}</p>
  <p><strong>Opened (ms):</strong> {esc(format_ms(incident["opened_at_ms"]))}</p>
  <p><strong>Last seen (ms):</strong> {esc(format_ms(incident["last_seen_at_ms"]))}</p>
</body>
</html>'''


def make_handler(data_root: Path):
    class FeeConsoleHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _send(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = unquote(self.path.split('?', 1)[0])
            if path == '/':
                body = render_index_page(build_summary(data_root)).encode('utf-8')
                self._send(200, 'text/html; charset=utf-8', body)
                return
            if path == '/api/summary':
                body = json.dumps(build_summary(data_root), sort_keys=True).encode('utf-8')
                self._send(200, 'application/json', body)
                return
            if path.startswith('/incidents/'):
                incident_id = path[len('/incidents/'):]
                if not incident_id:
                    self._send(404, 'text/plain; charset=utf-8', b'Not found')
                    return
                incident = find_incident(read_incidents(data_root), incident_id)
                if incident is None:
                    self._send(404, 'text/plain; charset=utf-8', b'Not found')
                    return
                body = render_incident_page(incident).encode('utf-8')
                self._send(200, 'text/html; charset=utf-8', body)
                return
            self._send(404, 'text/plain; charset=utf-8', b'Not found')

    return FeeConsoleHandler


def serve(host: str, port: int, data_root: Path) -> None:
    server = ThreadingHTTPServer((host, port), make_handler(data_root))
    print(f'fee console listening on http://{host}:{port} (root={data_root})')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main() -> int:
    ap = argparse.ArgumentParser(description='Read-only fee-first demo console')
    ap.add_argument('--host', default=DEFAULT_HOST)
    ap.add_argument('--port', type=int, default=DEFAULT_PORT)
    ap.add_argument('--root', default=str(ROOT))
    args = ap.parse_args()
    serve(args.host, args.port, Path(args.root))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
