#!/usr/bin/env python3
"""meteoratrader cron wrapper: runs the repo watcher, then decides whether the
LLM trade-decision job is worth invoking.

Additions over the original wrapper (2026-07-03 self-learning update):
1. Quota guard — when every Codex account is exhausted (auth.json
   codex_usage.limit_reached / last_status exhausted), skip the LLM trigger:
   the attempt would 429 anyway. Fail-open: any parse problem means schedule
   normally. Suppressed wakes are logged and re-fire naturally once quota
   returns because wake conditions persist.
2. Learning-artifact refresh — after each watcher tick, rebuild the position
   ledger, equity mark, and strategy scorecard (deterministic local scripts).
3. Health alerts via scripts/notify.py (no-op until TELEGRAM_BOT_TOKEN and
   TELEGRAM_CHAT_ID exist in ~/.hermes/.env): quota exhausted, decision
   layer down while positions are open, stuck manual-review pending.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(os.environ.get('METEORA_AGENT_DIR', str(Path.home() / 'meteora-agent')))
PROFILE = 'meteoratrader'
TRADE_DECISION_JOB_ID = 'a9b6df1b9a2c'
TRIGGER_LOG = ROOT / 'logs' / 'watcher_triggers.jsonl'
RUNNER_LOG = ROOT / 'logs' / 'watcher_trigger_runner.log'
TRIGGER_LOCK = ROOT / 'state' / 'trade_decision_trigger.lock'
TRADE_DECISION_CONTROL = ROOT / 'config' / 'trade_decision_control.json'
AUTH_JSON = Path.home() / '.hermes' / 'auth.json'
DELAY_SECONDS = 20
CLAIM_TTL_SECONDS = 300
LEARNING_STALE_GRACE_HOURS = 2
LEARNING_TARGET_JOBS = (
    ('meteorareflect', '80091d901ebe', 4.0),
    ('meteoralab', '47ea55e6c27b', 6.0),
    ('meteoraresearch', '8e9c111efdb3', 6.0),
)
DECISION_DOWN_ALERT_AFTER_MS = 3 * 3600 * 1000
STUCK_PENDING_ALERT_AFTER_MS = 6 * 3600 * 1000
SCHEMA_LEAK_STATE = ROOT / 'state' / 'schema_leak_check.json'
POSTURE_FALLBACK_AFTER_MS = 1 * 3600 * 1000


def append_trigger_log(row: dict) -> None:
    try:
        TRIGGER_LOG.parent.mkdir(parents=True, exist_ok=True)
        with TRIGGER_LOG.open('a') as f:
            f.write(json.dumps(row, sort_keys=True, separators=(',', ':')) + '\n')
    except Exception:
        pass  # logging must never kill the tick (disk-full incident class)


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
    over-limit. The trader runs on xai-oauth with openai-codex as the Hermes
    fallback chain, so a single healthy account anywhere means the trigger is
    worth attempting."""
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
        return False  # fail-open: never block trading on a parse error


HEAVY_REFRESH_INTERVAL_S = 30 * 60  # ledger/trends parse full snapshot history


def _stale(path: Path, max_age_s: int) -> bool:
    try:
        return time.time() - path.stat().st_mtime > max_age_s
    except Exception:
        return True


def refresh_learning_artifacts() -> None:
    # Cheap every tick (read only the latest packet / small files); heavy
    # history-parsers at most every 30 min. The heavy per-tick parses of a
    # 67MB file contributed to OOM kills on this 2GB box (2026-07-03).
    cmds = [
        ['python3', 'scripts/compact_features.py'],
        ['python3', 'scripts/equity_mark.py'],
        ['python3', 'scripts/strategy_scorecard.py'],
        ['python3', 'scripts/lesson_lint.py'],
    ]
    heavy = []
    if _stale(ROOT / 'history' / 'position_ledger.jsonl', HEAVY_REFRESH_INTERVAL_S):
        heavy.append(['python3', 'scripts/position_ledger.py'])
    if _stale(ROOT / 'history' / 'prediction_grades.jsonl', HEAVY_REFRESH_INTERVAL_S):
        heavy.append(['python3', 'scripts/grade_predictions.py'])
    cmds = heavy + cmds
    if _stale(ROOT / 'research' / 'market_trends.json', HEAVY_REFRESH_INTERVAL_S):
        cmds.append(['python3', 'scripts/market_trends.py'])
    if _stale(ROOT / 'research' / 'rubric_report.json', HEAVY_REFRESH_INTERVAL_S):
        cmds.append(['python3', 'scripts/rubric_report.py'])
    for cmd in cmds:
        try:
            proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=120)
            if proc.returncode != 0:
                append_trigger_log({'event': 'learning_refresh_failed', 'cmd': cmd[1],
                                    'stderr_tail': (proc.stderr or '')[-300:]})
        except Exception as exc:
            append_trigger_log({'event': 'learning_refresh_failed', 'cmd': cmd[1], 'error': type(exc).__name__})


def enforce_invalidations() -> None:
    try:
        proc = subprocess.run(
            ['python3', 'scripts/invalidation_enforcer.py'],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=360,
        )
        if proc.returncode != 0:
            notify('invalidation_enforcer_failed', 'Deterministic invalidation enforcer failing; positions may be unprotected.', 'invalidation_enforcer_failed', 6 * 3600)
            append_trigger_log({'event': 'invalidation_enforcer_failed',
                                'returncode': proc.returncode,
                                'stderr_tail': (proc.stderr or '')[-300:]})
    except Exception as exc:
        notify('invalidation_enforcer_failed', f'Deterministic invalidation enforcer failed: {type(exc).__name__}; positions may be unprotected.', 'invalidation_enforcer_failed', 6 * 3600)
        append_trigger_log({'event': 'invalidation_enforcer_failed', 'error': type(exc).__name__})


def refresh_market_posture_if_stale() -> None:
    try:
        posture_path = ROOT / 'research' / 'market_posture.json'
        reason = None
        now = int(time.time() * 1000)
        if not posture_path.exists():
            reason = 'missing'
        else:
            raw = json.loads(posture_path.read_text())
            valid_until = raw.get('valid_until_ms') if isinstance(raw, dict) else None
            if isinstance(valid_until, (int, float)) and valid_until < now - POSTURE_FALLBACK_AFTER_MS:
                reason = 'expired'
        if reason is None:
            return
        proc = subprocess.run(
            ['python3', 'scripts/posture.py', 'compute'],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            append_trigger_log({'event': 'posture_compute_failed',
                                'reason': reason,
                                'returncode': proc.returncode,
                                'stderr_tail': (proc.stderr or '')[-300:]})
            return
        try:
            result = json.loads(proc.stdout)
        except Exception:
            result = {}
        if isinstance(result, dict) and result.get('ok') is False:
            append_trigger_log({'event': 'posture_compute_refused',
                                'reason': reason,
                                'stdout_tail': (proc.stdout or '')[-300:]})
    except Exception:
        pass


def trade_decision_control_enabled(control_path: Path | None = None) -> bool:
    path = TRADE_DECISION_CONTROL if control_path is None else control_path
    try:
        raw = json.loads(path.read_text())
    except Exception:
        return False
    return raw.get('enabled') is True


def _parse_iso_datetime(value: str) -> datetime | None:
    try:
        then = datetime.fromisoformat(value)
        if then.tzinfo is None:
            then = then.replace(tzinfo=timezone.utc)
        return then
    except Exception:
        return None


def _find_job_by_id(jobs_data: dict, job_id: str) -> dict | None:
    for job in jobs_data.get('jobs') or []:
        if job.get('id') == job_id:
            return job
    return None


def learning_jobs_path(profile: str, jobs_root: Path = Path.home() / '.hermes' / 'profiles') -> Path:
    return jobs_root / profile / 'cron' / 'jobs.json'


def check_learning_target_jobs(
    *,
    jobs_root: Path = Path.home() / '.hermes' / 'profiles',
    now: datetime | None = None,
    notify_fn=notify,
) -> dict:
    now = now or datetime.now(timezone.utc)
    checked = 0
    incidents = 0
    for profile, job_id, interval_hours in LEARNING_TARGET_JOBS:
        checked += 1
        path = learning_jobs_path(profile, jobs_root)
        try:
            job = _find_job_by_id(json.loads(path.read_text()), job_id)
        except Exception as exc:
            notify_fn(
                'learning_target_unreadable',
                f'[HERMES] ⚠️ Learning target unreadable\n'
                f'IMPACT: Cannot read {path}: {type(exc).__name__}; {profile}/{job_id} health is unknown.\n'
                'ACTION: Inspect Hermes cron jobs.json for that profile.',
                f'learning_target_unreadable:{profile}:{job_id}',
                24 * 3600,
            )
            incidents += 1
            continue
        if job is None:
            notify_fn(
                'learning_target_missing',
                f'[HERMES] ⚠️ Learning target missing\n'
                f'IMPACT: Job {job_id} not found in {path}; the learning loop may be stalled.\n'
                'ACTION: Restore the Hermes cron job definition for that profile.',
                f'learning_target_missing:{profile}:{job_id}',
                24 * 3600,
            )
            incidents += 1
            continue
        state = job.get('state')
        fire_claim = job.get('fire_claim')
        if fire_claim is not None:
            claim_at = _parse_iso_datetime(fire_claim.get('at')) if isinstance(fire_claim, dict) else None
            if claim_at is not None and (now - claim_at).total_seconds() >= CLAIM_TTL_SECONDS:
                age_h = (now - claim_at).total_seconds() / 3600
                notify_fn(
                    'learning_stale_claim',
                    f'[HERMES] ⚠️ Stale learning fire claim\n'
                    f'IMPACT: {profile}/{job_id} has a stale fire_claim ({age_h:.1f}h old) while state={state!r}; '
                    'target work may not be scheduling.\n'
                    'ACTION: Hermes should reclaim stale claims; verify the learning wrapper is firing.',
                    f'learning_stale_claim:{profile}:{job_id}',
                    24 * 3600,
                )
                incidents += 1
        if job.get('last_status') == 'error':
            error = str(job.get('last_error') or '')[:160]
            notify_fn(
                'learning_target_error',
                f'[HERMES] ⚠️ Learning target error\n'
                f'IMPACT: {profile}/{job_id}: {error}\n'
                'ACTION: Check Hermes cron logs and the learning wrapper for that profile.',
                f'learning_target_error:{profile}:{job_id}',
                24 * 3600,
            )
            incidents += 1
        elif job.get('last_status') == 'ok':
            last_run_at = job.get('last_run_at')
            overdue = False
            hours_since = None
            if last_run_at is None:
                overdue = True
            else:
                then = _parse_iso_datetime(last_run_at)
                if then is None:
                    overdue = True
                else:
                    hours_since = (now - then).total_seconds() / 3600
                    overdue = hours_since >= interval_hours + LEARNING_STALE_GRACE_HOURS
            if overdue:
                detail = f'{hours_since:.1f}h ago' if hours_since is not None else 'never recorded'
                notify_fn(
                    'learning_target_overdue',
                    f'[HERMES] ⚠️ Learning target overdue\n'
                    f'IMPACT: {profile}/{job_id} last successful run was {detail}; '
                    f'expected every {interval_hours:g}h (+{LEARNING_STALE_GRACE_HOURS}h grace).\n'
                    'ACTION: Check Hermes cron logs and the learning wrapper for that profile.',
                    f'learning_target_overdue:{profile}:{job_id}',
                    24 * 3600,
                )
                incidents += 1
    return {'checked': checked, 'incidents': incidents}


def decision_acted_on_position(position: str, since_ms: int) -> bool:
    try:
        lines = (ROOT / 'logs' / 'decisions.jsonl').read_text().splitlines()
    except Exception:
        return False
    for line in reversed(lines[-100:]):
        try:
            row = json.loads(line)
        except Exception:
            continue
        ts = row.get('ts_ms')
        if not isinstance(ts, int) or ts < since_ms:
            continue
        if row.get('position') == position and row.get('action') in ('close', 'rebalance', 'claim_fees'):
            return True
        execution = row.get('execution_status')
        if isinstance(execution, dict) and execution.get('position') == position and row.get('action') in ('close', 'rebalance'):
            return True
    return False


def health_alerts() -> None:
    now = int(time.time() * 1000)
    try:
        positions = json.loads((ROOT / 'state' / 'open_positions.json').read_text())
    except Exception:
        positions = []
    if positions:
        last_decision_ms = 0
        try:
            lines = (ROOT / 'logs' / 'decisions.jsonl').read_text().splitlines()
            for line in reversed(lines[-50:]):
                try:
                    ts = json.loads(line).get('ts_ms')
                    if isinstance(ts, int):
                        last_decision_ms = ts
                        break
                except Exception:
                    continue
        except Exception:
            pass
        if last_decision_ms and now - last_decision_ms > DECISION_DOWN_ALERT_AFTER_MS:
            hours = (now - last_decision_ms) / 3600000
            notify(
                'decision_layer_down',
                f'[HERMES] ⚠️ Decision layer down\n'
                f'IMPACT: No successful trade decision for {hours:.1f}h while {len(positions)} positions are open.\n'
                'ACTION: Check trade-decision cron job and Codex/API access.',
                'decision_layer_down',
                12 * 3600,
            )
    try:
        pending = json.loads((ROOT / 'state' / 'pending_transactions.json').read_text())
    except Exception:
        pending = []
    for p in pending:
        if p.get('manual_review_required'):
            age_ms = now - int(p.get('created_at_ms') or now)
            if age_ms > STUCK_PENDING_ALERT_AFTER_MS:
                notify(
                    'stuck_pending_transaction',
                    f'[HERMES] ⚠️ Stuck pending transaction\n'
                    f"IMPACT: Pending {p.get('action')} on position {str(p.get('position'))[:8]}… needs manual review "
                    f"({age_ms / 3600000:.1f}h old); only that position is blocked.\n"
                    'ACTION: Reconcile or clear the pending transaction manually.',
                    'stuck_pending',
                    24 * 3600,
                )
            break
    try:
        posture = json.loads((ROOT / 'research' / 'market_posture.json').read_text())
        valid_until_ms = posture.get('valid_until_ms')
        if isinstance(valid_until_ms, int) and now - valid_until_ms > 3600 * 1000:
            hours_stale = (now - valid_until_ms) / 3600000
            notify(
                'posture_stale',
                f'[HERMES] ⚠️ Market posture stale\n'
                f'IMPACT: market_posture.json expired {hours_stale:.1f}h ago; sizing ceiling degrades to the conservative default while stale.\n'
                'ACTION: Check meteoraresearch cron job and market posture refresh.',
                'posture_stale',
                21600,
            )
    except Exception:
        pass
    # Learning target accountability: wrapper ticker success hid reflection/lab outages.
    try:
        check_learning_target_jobs()
    except Exception:
        pass
    # Learning-artifact integrity: these refresh every 5 minutes; silence means
    # the loops downstream are grading stale data.
    try:
        sc = ROOT / 'research' / 'strategy_scorecard.json'
        if sc.exists() and now / 1000 - sc.stat().st_mtime > 2 * 3600:
            notify('learning_artifacts_stale',
                   'strategy_scorecard.json has not refreshed in >2h; ledger/equity/trends pipeline may be broken.',
                   'artifacts_stale', 6 * 3600)
    except Exception:
        pass
    try:
        lint = json.loads((ROOT / 'state' / 'lesson_lint.json').read_text())
        violations = lint.get('violations') or []
        violation_count = int(lint.get('violation_count') or len(violations))
        if violation_count > 0:
            counts = {}
            for v in violations:
                code = v.get('code')
                if code:
                    counts[code] = counts.get(code, 0) + 1
            top_codes = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:3]
            codes = ', '.join(f'{code}={count}' for code, count in top_codes) or 'unknown'
            notify('lesson_lint',
                   f'MEMORY.md lesson hygiene has {violation_count} violation(s): {codes}.',
                   'lesson_lint', 24 * 3600)
    except Exception:
        pass
    try:
        registry = json.loads((ROOT / 'state' / 'invalidation_registry.json').read_text())
    except Exception:
        registry = {}
    pos_values = {p.get('position'): float(p.get('value_usd') or 0) for p in positions if p.get('position')}
    for pos_addr, entry in registry.items():
        since = entry.get('econ_oor_since_ms')
        if not isinstance(since, int):
            continue
        max_hours = float(entry.get('max_econ_oor_hours') or 2.0)
        hours = (now - since) / 3600000.0
        if hours < 3 * max_hours:
            continue
        if decision_acted_on_position(pos_addr, since):
            continue
        idle = pos_values.get(pos_addr, 0.0)
        notify(
            'invalidation_unactioned',
            f'Position {pos_addr[:8]}… economically OOR {hours:.1f}h (>={3 * max_hours:.1f}h) without close/rebalance; ~${idle:.0f} idle.',
            f'invalidation_unactioned:{pos_addr}',
            6 * 3600,
        )
    # Surface newly auto-resolved items: FYI for the human, never a trading pause.
    try:
        queue_path = ROOT / 'state' / 'attention_queue.jsonl'
        if queue_path.exists():
            rows = [json.loads(l) for l in queue_path.read_text().splitlines() if l.strip()]
            fresh = [r for r in rows if now - int(r.get('ts_ms') or 0) < 6 * 3600 * 1000]
            if fresh:
                latest = fresh[-1]
                notify('attention_queue',
                       f"{len(fresh)} item(s) auto-resolved for later human review; latest: {latest.get('kind')} "
                       f"({latest.get('action')} on {str(latest.get('position'))[:8]}…). Trading continues.",
                       'attention_queue', 6 * 3600)
    except Exception:
        pass
    # Decision schema enforcement leaks when rows are appended to decisions.jsonl
    # without journal.py (append-open file bypasses the validator).
    try:
        try:
            leak_state = json.loads(SCHEMA_LEAK_STATE.read_text())
        except Exception:
            leak_state = {}
        last_line = int(leak_state.get('last_line') or 0)
        decisions_path = ROOT / 'logs' / 'decisions.jsonl'
        new_lines: list[str] = []
        line_count = last_line
        if decisions_path.exists():
            with decisions_path.open() as f:
                for i, line in enumerate(f):
                    if i >= last_line:
                        new_lines.append(line)
                    line_count = i + 1
        corrupt_lines = 0
        for line in new_lines:
            if not line.strip():
                continue
            try:
                json.loads(line)
            except Exception:
                corrupt_lines += 1
        if corrupt_lines:
            notify(
                'decisions_corrupt_lines',
                f'{corrupt_lines} unparseable lines in logs/decisions.jsonl',
                'decisions_corrupt',
                6 * 3600,
            )
        for line in new_lines:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get('schema_version') != 2:
                action = row.get('action') or 'unknown'
                ts = row.get('ts_ms') or '?'
                notify(
                    'decision_schema_leak',
                    f'Decision row appended without schema_version 2: action={action} ts={ts}. '
                    'Use journal.py decisions --json, not direct JSONL writes.',
                    'schema_leak',
                    6 * 3600,
                )
                break
        if line_count != last_line:
            SCHEMA_LEAK_STATE.parent.mkdir(parents=True, exist_ok=True)
            SCHEMA_LEAK_STATE.write_text(json.dumps({'last_line': line_count}, sort_keys=True))
    except Exception:
        pass


def schedule_trade_decision(reasons: list[str]) -> None:
    if not trade_decision_control_enabled():
        append_trigger_log({
            'event': 'trade_decision_trigger_suppressed_control_disabled',
            'wakeAgent': True,
            'reasons': reasons,
            'control_path': str(TRADE_DECISION_CONTROL),
        })
        return
    # Schedule the LLM trader after this no-agent cron tick releases locks.
    TRIGGER_LOCK.parent.mkdir(parents=True, exist_ok=True)
    RUNNER_LOG.parent.mkdir(parents=True, exist_ok=True)
    reason_json = json.dumps(reasons, separators=(',', ':'))
    inner = (
        'set -e; '
        f'hermes --profile {shlex.quote(PROFILE)} cron resume {shlex.quote(TRADE_DECISION_JOB_ID)}; '
        f'hermes --profile {shlex.quote(PROFILE)} cron run {shlex.quote(TRADE_DECISION_JOB_ID)}'
    )
    cmd = (
        f'set -e; sleep {DELAY_SECONDS}; cd {shlex.quote(str(ROOT))}; '
        f'{{ echo "--- $(date -u +%Y-%m-%dT%H:%M:%SZ) trigger start reasons={shlex.quote(reason_json)} ---"; '
        f'flock -n {shlex.quote(str(TRIGGER_LOCK))} bash -lc {shlex.quote(inner)}; '
        f'rc=$?; echo "--- $(date -u +%Y-%m-%dT%H:%M:%SZ) trigger end rc=$rc ---"; }} '
        f'>> {shlex.quote(str(RUNNER_LOG))} 2>&1'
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
        'event': 'trade_decision_trigger_scheduled',
        'wakeAgent': True,
        'reasons': reasons,
        'delay_seconds': DELAY_SECONDS,
        'runner_log': str(RUNNER_LOG),
    })


def main() -> int:
    proc = subprocess.run(
        ['python3', 'scripts/market_watch.py', '--once', '--print-summary'],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
    )

    # Preserve the no_agent job's stdout contract: market-watch output remains
    # exactly the watcher summary JSON. Trigger diagnostics go to logs.
    if proc.stdout:
        sys.stdout.write(proc.stdout)
        if not proc.stdout.endswith('\n'):
            sys.stdout.write('\n')
    if proc.stderr:
        sys.stderr.write(proc.stderr)

    if proc.returncode != 0:
        append_trigger_log({
            'event': 'watcher_failed',
            'returncode': proc.returncode,
            'stderr_tail': (proc.stderr or '')[-1000:],
        })
        return proc.returncode

    for telemetry_step in (refresh_learning_artifacts, health_alerts, refresh_market_posture_if_stale):
        try:
            telemetry_step()
        except Exception as exc:
            append_trigger_log({'event': 'telemetry_step_failed', 'step': telemetry_step.__name__, 'error': type(exc).__name__})
    enforce_invalidations()

    try:
        summary = json.loads(proc.stdout)
    except Exception as exc:
        append_trigger_log({
            'event': 'watcher_output_parse_failed',
            'error': type(exc).__name__,
            'stdout_tail': (proc.stdout or '')[-1000:],
        })
        return 0

    wake = bool(summary.get('wakeAgent'))
    reasons = [r.get('code') for r in summary.get('reasons', []) if isinstance(r, dict)]
    if not wake:
        append_trigger_log({'event': 'no_wake', 'wakeAgent': False, 'reasons': reasons})
        return 0

    if codex_quota_exhausted():
        append_trigger_log({'event': 'trigger_suppressed_quota_exhausted', 'wakeAgent': True, 'reasons': reasons})
        notify(
            'quota_exhausted',
            f'[HERMES] 🛑 Codex quota exhausted\n'
            f'IMPACT: All Codex accounts over limit; suppressing LLM wake (reasons: {", ".join(reasons)}).\n'
            'ACTION: Wake conditions persist and will fire automatically once quota resets.',
            'quota_exhausted',
            6 * 3600,
        )
        return 0

    schedule_trade_decision(reasons)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
