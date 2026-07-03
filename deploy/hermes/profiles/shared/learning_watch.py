#!/usr/bin/env python3
"""Learning-profile cron wrapper: quota-guarded, interval-preserving trigger for
research / lab / reflection LLM jobs.

Mirrors meteoratrader's market_watch.py trade-decision trigger pattern:
1. Due check — read the profile's Hermes cron jobs.json (last_status / last_run_at)
   while hourly cron enables natural retry when quota-starved or failed.
2. Quota guard — skip LLM when every Codex account is exhausted (fail-open on parse).
3. Single-flight flock per profile; detached hermes cron run after a short delay.
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path('/root/meteora-agent')
TRIGGER_LOG = ROOT / 'logs' / 'watcher_triggers.jsonl'
AUTH_JSON = Path('/root/.hermes/auth.json')
DELAY_SECONDS = 20


def append_trigger_log(row: dict) -> None:
    TRIGGER_LOG.parent.mkdir(parents=True, exist_ok=True)
    with TRIGGER_LOG.open('a') as f:
        f.write(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n')


def notify(event: str, message: str, dedupe_key: str, min_interval_seconds: int) -> None:
    try:
        subprocess.run(
            ['python3', 'scripts/notify.py', '--event', event, '--message', message,
             '--dedupe-key', dedupe_key, '--min-interval-seconds', str(min_interval_seconds)],
            cwd=str(ROOT), capture_output=True, timeout=30,
        )
    except Exception:
        pass


def codex_quota_exhausted() -> bool:
    """True only when EVERY provider pool has all accounts positively marked
    over-limit. Fail-open: any parse problem means schedule normally."""
    try:
        auth = json.loads(AUTH_JSON.read_text())
        pools = auth.get('credential_pool') or {}
        if not pools:
            return False
        saw_account = False
        for accounts in pools.values():
            for acct in accounts or []:
                saw_account = True
                usage = acct.get('codex_usage') or {}
                limit_reached = bool(usage.get('limit_reached'))
                exhausted = acct.get('last_status') == 'exhausted'
                if not (limit_reached or exhausted):
                    return False  # at least one account somewhere looks usable
        return saw_account
    except Exception:
        return False  # fail-open: never block learning on a parse error


def jobs_path(profile: str) -> Path:
    return Path(f'/root/.hermes/profiles/{profile}/cron/jobs.json')


def lock_path(profile: str) -> Path:
    return ROOT / 'state' / f'learning_watch.{profile}.lock'


def runner_log_path(profile: str) -> Path:
    return ROOT / 'logs' / f'learning_watch_{profile}.log'


def load_job(profile: str, job_id: str) -> dict | None:
    try:
        data = json.loads(jobs_path(profile).read_text())
        for job in data.get('jobs') or []:
            if job.get('id') == job_id:
                return job
    except Exception:
        pass
    return None


def is_in_flight(job: dict) -> bool:
    if job.get('fire_claim') is not None:
        return True
    return job.get('state') == 'running'


def is_due(job: dict | None, interval_hours: float) -> bool:
    if job is None:
        return True
    if job.get('last_status') != 'ok':
        return True
    last_run_at = job.get('last_run_at')
    if last_run_at is None:
        return True
    try:
        then = datetime.fromisoformat(last_run_at)
        if then.tzinfo is None:
            then = then.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        return (now - then) >= timedelta(hours=interval_hours)
    except Exception:
        return True  # fail-open: treat as due on parse error


def schedule_learning_job(profile: str, job_id: str) -> None:
    # Schedule the LLM job after this no-agent cron tick releases locks.
    lock = lock_path(profile)
    runner_log = runner_log_path(profile)
    lock.parent.mkdir(parents=True, exist_ok=True)
    runner_log.parent.mkdir(parents=True, exist_ok=True)
    inner = f'hermes --profile {shlex.quote(profile)} cron run {shlex.quote(job_id)}'
    cmd = (
        f'set -e; sleep {DELAY_SECONDS}; cd {shlex.quote(str(ROOT))}; '
        f'{{ echo "--- $(date -u +%Y-%m-%dT%H:%M:%SZ) learning trigger start '
        f'profile={shlex.quote(profile)} job={shlex.quote(job_id)} ---"; '
        f'flock -n {shlex.quote(str(lock))} bash -lc {shlex.quote(inner)}; '
        f'rc=$?; echo "--- $(date -u +%Y-%m-%dT%H:%M:%SZ) learning trigger end rc=$rc ---"; '
        f'exit $rc; }} >> {shlex.quote(str(runner_log))} 2>&1'
    )
    subprocess.Popen(
        ['bash', '-lc', cmd],
        cwd=str(ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    append_trigger_log({
        'event': 'learning_trigger_scheduled',
        'profile': profile,
        'job_id': job_id,
        'delay_seconds': DELAY_SECONDS,
        'runner_log': str(runner_log),
    })


def main() -> int:
    parser = argparse.ArgumentParser(description='Quota-shielded learning-profile cron wrapper')
    parser.add_argument('--profile', required=True)
    parser.add_argument('--job-id', required=True)
    parser.add_argument('--interval-hours', type=float, required=True)
    args = parser.parse_args()

    job = load_job(args.profile, args.job_id)
    if job is not None and is_in_flight(job):
        return 0

    if not is_due(job, args.interval_hours):
        return 0

    if codex_quota_exhausted():
        append_trigger_log({
            'event': 'learning_trigger_suppressed_quota_exhausted',
            'profile': args.profile,
        })
        notify(
            'learning_quota_exhausted',
            f'All Codex accounts over limit; suppressing {args.profile} learning run. '
            'Will retry hourly once quota resets.',
            f'learning_quota_{args.profile}',
            6 * 3600,
        )
        return 0

    schedule_learning_job(args.profile, args.job_id)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
