#!/usr/bin/env python3
"""Telegram notifier for the Meteora agent.

Reads TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID from ~/.hermes/.env (or the
process environment). Safe by design: exits 0 and reports not_configured when
credentials are missing, never prints token values, and rate-limits repeated
alerts through a dedupe key in state/notify_state.json.

Usage:
  python3 scripts/notify.py --event quota_exhausted --message "..." \
      [--dedupe-key quota_exhausted --min-interval-seconds 21600] [--dry-run]
"""
from __future__ import annotations
import argparse, json, os, re, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERMES_ENV = Path.home() / '.hermes' / '.env'
STATE_PATH = ROOT / 'state' / 'notify_state.json'
MAX_TEXT = 3500


def env_value(name: str) -> str | None:
    if os.getenv(name):
        return os.getenv(name)
    try:
        for line in HERMES_ENV.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith('#') and line.split('=', 1)[0].strip() == name:
                return line.split('=', 1)[1].strip().strip('"').strip("'")
    except Exception:
        return None
    return None


def redact(text: str) -> str:
    return re.sub(r'bot[0-9]+:[A-Za-z0-9_-]+', 'bot<redacted>', str(text))


def load_state() -> dict:
    try:
        return json.loads(STATE_PATH.read_text()) if STATE_PATH.exists() else {}
    except Exception:
        return {}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE_PATH.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(state, sort_keys=True))
    os.replace(tmp, STATE_PATH)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--event', required=True)
    ap.add_argument('--message', required=True)
    ap.add_argument('--dedupe-key')
    ap.add_argument('--min-interval-seconds', type=int, default=0)
    ap.add_argument('--severity')
    ap.add_argument('--incident-id')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    out = {'event': args.event, 'sent': False}
    if args.severity:
        out['severity'] = args.severity
    if args.incident_id:
        out['incident_id'] = args.incident_id
    now_ms = int(time.time() * 1000)

    if args.dedupe_key and args.min_interval_seconds > 0:
        state = load_state()
        last = int(state.get(args.dedupe_key) or 0)
        if now_ms - last < args.min_interval_seconds * 1000:
            out['reason'] = 'suppressed_by_dedupe'
            print(json.dumps(out, sort_keys=True))
            return 0

    token = env_value('TELEGRAM_BOT_TOKEN')
    # TELEGRAM_HOME_CHANNEL is the Hermes gateway's chat id; reuse it so one
    # Telegram config serves both the gateway and these alerts.
    chat_id = env_value('TELEGRAM_CHAT_ID') or env_value('TELEGRAM_HOME_CHANNEL')
    if not token or not chat_id:
        out['reason'] = 'not_configured'
        print(json.dumps(out, sort_keys=True))
        return 0

    header = f"[meteora-agent] {args.event}"
    if args.severity or args.incident_id:
        tags = " ".join(part for part in (args.severity, args.incident_id) if part)
        header = f"{header} [{tags}]"
    text = f"{header}\n{args.message}"[:MAX_TEXT]
    if args.dry_run:
        out.update(sent=False, reason='dry_run')
        print(json.dumps(out, sort_keys=True))
        return 0

    try:
        body = urllib.parse.urlencode({'chat_id': chat_id, 'text': text}).encode()
        req = urllib.request.Request(f'https://api.telegram.org/bot{token}/sendMessage', data=body)
        with urllib.request.urlopen(req, timeout=15) as resp:
            ok = json.loads(resp.read().decode()).get('ok', False)
        out['sent'] = bool(ok)
    except Exception as exc:
        out['reason'] = redact(f'{type(exc).__name__}: {exc}')[:300]
        print(json.dumps(out, sort_keys=True))
        return 0

    if out['sent'] and args.dedupe_key:
        state = load_state()
        state[args.dedupe_key] = now_ms
        save_state(state)
    print(json.dumps(out, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
