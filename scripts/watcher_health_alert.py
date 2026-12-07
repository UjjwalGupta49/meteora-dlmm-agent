#!/usr/bin/env python3
"""Page when critical Hermes watcher cron jobs are failing."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import scripts.incidents as incidents

ROOT = Path(__file__).resolve().parents[1]
JOBS_JSON_PATH = Path.home() / '.hermes' / 'profiles' / 'meteoratrader' / 'cron' / 'jobs.json'
WATCHED_JOBS = {'meteora-market-watch', 'meteora-trade-decision'}
SEVERITY = 'P1'


def notify_command(
    event: str,
    message: str,
    dedupe_key: str,
    *,
    incident_id: str | None = None,
) -> list[str]:
    cmd = [
        'python3',
        'scripts/notify.py',
        '--event',
        event,
        '--message',
        message,
        '--dedupe-key',
        dedupe_key,
        '--min-interval-seconds',
        '3600',
        '--severity',
        SEVERITY,
    ]
    if incident_id:
        cmd.extend(['--incident-id', incident_id])
    return cmd


def run_notify(
    runner,
    event: str,
    message: str,
    dedupe_key: str,
    *,
    incident_id: str | None = None,
) -> None:
    try:
        runner(
            notify_command(
                event,
                message,
                dedupe_key,
                incident_id=incident_id,
            ),
            cwd=str(ROOT),
            capture_output=True,
            timeout=30,
        )
    except Exception:
        pass


def record_incident(
    incidents_root: Path,
    event: str,
    message: str,
    dedupe_key: str,
) -> str | None:
    try:
        return incidents.upsert_incident(
            incidents_root,
            severity=SEVERITY,
            event=event,
            message=message,
            dedupe_key=dedupe_key,
        )
    except Exception:
        return None


def page_watcher_issue(
    runner,
    incidents_root: Path,
    event: str,
    message: str,
    dedupe_key: str,
) -> None:
    incident_id = record_incident(
        incidents_root,
        event,
        message,
        dedupe_key,
    )
    run_notify(
        runner,
        event,
        message,
        dedupe_key,
        incident_id=incident_id,
    )


def iter_jobs(data) -> list[dict]:
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict) and isinstance(data.get('jobs'), list):
        rows = data['jobs']
    elif isinstance(data, dict):
        rows = list(data.values())
    else:
        rows = []
    return [row for row in rows if isinstance(row, dict)]


def check_watcher_health(
    jobs_path: Path = JOBS_JSON_PATH,
    runner=subprocess.run,
    incidents_root: Path = ROOT,
) -> dict:
    try:
        jobs = iter_jobs(json.loads(Path(jobs_path).read_text()))
    except Exception as exc:
        page_watcher_issue(
            runner,
            incidents_root,
            'watcher_health_unreadable',
            f'Unable to read {jobs_path}: {type(exc).__name__}',
            'watcher_health_unreadable',
        )
        return {'ok': False, 'unreadable': True, 'error': type(exc).__name__, 'notified': 1}

    error_jobs = []
    seen_names = {job.get('name') for job in jobs}
    for missing in sorted(WATCHED_JOBS - seen_names):
        page_watcher_issue(
            runner,
            incidents_root,
            'watcher_job_missing',
            f'{missing}: not present in gateway jobs.json (renamed or deleted?)',
            f'watcher_job_missing:{missing}',
        )
        error_jobs.append(missing)
    for job in jobs:
        name = job.get('name')
        if name not in WATCHED_JOBS or job.get('last_status') != 'error':
            continue
        page_watcher_issue(
            runner,
            incidents_root,
            'watcher_job_error',
            f'{name}: job status is error',
            f'watcher_job_error:{name}',
        )
        error_jobs.append(name)
    return {'ok': True, 'unreadable': False, 'error_jobs': error_jobs, 'notified': len(error_jobs)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--jobs-json', type=Path, default=JOBS_JSON_PATH)
    args = parser.parse_args(argv)
    result = check_watcher_health(jobs_path=args.jobs_json)
    print(json.dumps(result, sort_keys=True, separators=(',', ':')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
