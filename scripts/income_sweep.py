#!/usr/bin/env python3
"""Claim LP fees, convert claimed HYPE fees to USDC, and ledger income."""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPEN_POSITIONS_PATH = "state/open_positions.json"
LIMITS_PATH = "config/trading_limits.json"
PENDING_PATH = "state/pending_transactions.json"
STATE_PATH = "state/income_sweep_state.json"
LEDGER_PATH = "history/income_ledger.jsonl"
DEFAULT_CFG = {"min_claim_usd": 3.0, "min_claim_pct_of_value": 5.0}
DUST_FLOOR_USD = 0.25
IDEMPOTENCY_MS = 20 * 60 * 1000
MIN_SWAP_USD = 1.0


def load_json_required(path: Path, expected_type):
    try:
        value = json.loads(path.read_text())
    except Exception as exc:
        raise RuntimeError(f"unreadable_{path.name}:{type(exc).__name__}") from exc
    if not isinstance(value, expected_type):
        raise RuntimeError(f"invalid_{path.name}_type")
    return value


def load_json(path: Path, default):
    try:
        value = json.loads(path.read_text())
    except Exception:
        return default
    return value


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    os.replace(tmp, path)


def append_jsonl(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")


def as_float(value, default=0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def income_cfg(limits: dict) -> dict:
    cfg = dict(DEFAULT_CFG)
    extra = limits.get("income_sweep")
    if isinstance(extra, dict):
        cfg.update({key: extra[key] for key in cfg.keys() if key in extra})
    return cfg


def position_claimable(row: dict) -> float:
    return max(0.0, as_float(row.get("claimable_fee_usd")))


def eligible_positions(positions: list[dict], cfg: dict) -> list[dict]:
    min_claim = max(0.0, as_float(cfg.get("min_claim_usd"), DEFAULT_CFG["min_claim_usd"]))
    pct = max(0.0, as_float(cfg.get("min_claim_pct_of_value"), DEFAULT_CFG["min_claim_pct_of_value"]))
    batch = sum(position_claimable(row) for row in positions if isinstance(row, dict)) >= min_claim
    eligible = []
    for row in positions:
        if not isinstance(row, dict) or not row.get("pool") or not row.get("position"):
            continue
        claimable = position_claimable(row)
        value = max(0.0, as_float(row.get("value_usd")))
        pct_due = value > 0 and claimable >= (pct / 100.0) * value
        threshold_due = claimable >= min_claim or pct_due
        batch_due = batch and claimable >= DUST_FLOOR_USD
        if threshold_due or batch_due:
            eligible.append(row)
    return eligible


def is_recently_attempted(position: str, state: dict, now_ms: int) -> bool:
    last = ((state or {}).get("last_claimed_ms") or {}).get(position)
    return isinstance(last, int) and now_ms - last < IDEMPOTENCY_MS


def pending_blocks_position(position: str, pending_rows) -> bool:
    if not isinstance(pending_rows, list):
        return False
    # execution.py archives terminal intents out of the pending file, so any
    # claim_fees row still present for this position is treated as active.
    for row in pending_rows:
        if not isinstance(row, dict):
            continue
        if row.get("action") == "claim_fees" and row.get("position") == position:
            return True
    return False


def filter_claimable(positions: list[dict], state: dict, pending_rows, now_ms: int) -> tuple[list[dict], list[dict]]:
    claimable = []
    skipped = []
    for row in positions:
        position = row.get("position")
        if is_recently_attempted(position, state, now_ms):
            skipped.append({"position": position, "reason": "recent_claim_attempt"})
            continue
        if pending_blocks_position(position, pending_rows):
            skipped.append({"position": position, "reason": "pending_claim"})
            continue
        claimable.append(row)
    return claimable, skipped


def command_text(args: list[str]) -> str:
    return " ".join(args)


def run_command(runner, args: list[str], root: Path, timeout: int) -> subprocess.CompletedProcess:
    return runner(args, cwd=str(root), text=True, capture_output=True, timeout=timeout)


def notify_error(runner, root: Path, message: str) -> None:
    try:
        run_command(
            runner,
            [
                "python3",
                "scripts/notify.py",
                "--event",
                "income_sweep_error",
                "--message",
                message[:220],
                "--dedupe-key",
                "income_sweep",
                "--min-interval-seconds",
                "3600",
            ],
            root,
            30,
        )
    except Exception:
        pass


def result_ok(proc: subprocess.CompletedProcess) -> bool:
    if proc.returncode != 0:
        return False
    try:
        payload = json.loads(proc.stdout or "{}")
    except Exception:
        return True
    return bool(payload.get("ok", True))


def intent_from_proc(proc: subprocess.CompletedProcess, fallback: str) -> str:
    try:
        payload = json.loads(proc.stdout or "{}")
    except Exception:
        return fallback
    return str(payload.get("intentId") or payload.get("intent_id") or fallback)


def previous_running_total(path: Path) -> float:
    running = 0.0
    try:
        for line in path.read_text().splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if isinstance(row, dict) and isinstance(row.get("running_total_usd"), (int, float)):
                running = float(row["running_total_usd"])
    except Exception:
        pass
    return running


def claimed_hype_usd(row: dict) -> float:
    fee_y_usd = max(0.0, as_float(row.get("feeY_ui")))
    return max(0.0, position_claimable(row) - fee_y_usd)


def build_ledger_row(
    now_ms: int,
    successes: list[dict],
    claim_intents: list[str],
    swap_intent: str | None,
    swapped_usd: float,
    swap_skipped_reason: str | None,
    failures: list[dict],
    ledger_path: Path,
) -> dict:
    claimed_usd = sum(position_claimable(row) for row in successes)
    running_total = previous_running_total(ledger_path) + claimed_usd
    return {
        "ts_ms": now_ms,
        "claimed_usd": round(claimed_usd, 6),
        "swapped_usd": round(swapped_usd, 6) if swapped_usd else 0,
        "swap_skipped_reason": swap_skipped_reason,
        "tx_cost_usd": 0,
        "positions": [
            {"position": row.get("position"), "claimable_usd": round(position_claimable(row), 6)}
            for row in successes
        ],
        "claim_intents": claim_intents,
        "swap_intent": swap_intent,
        "failures": failures,
        "running_total_usd": round(running_total, 6),
    }


def sweep(root: Path = ROOT, runner=subprocess.run, dry_run: bool = False, now_ms: int | None = None) -> dict:
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    try:
        positions = load_json_required(root / OPEN_POSITIONS_PATH, list)
        limits = load_json_required(root / LIMITS_PATH, dict)
    except RuntimeError as exc:
        return {"ok": False, "reason": str(exc)}

    stop_path = limits.get("emergency_stop_path") or "state/emergency_stop"
    if (root / stop_path).exists():
        return {"ok": True, "skipped_reason": "emergency_stop"}

    cfg = income_cfg(limits)
    pending_rows = load_json(root / PENDING_PATH, [])
    state = load_json(root / STATE_PATH, {})
    if not isinstance(state, dict):
        state = {}
    state.setdefault("last_claimed_ms", {})

    eligible = eligible_positions(positions, cfg)
    to_claim, skipped = filter_claimable(eligible, state, pending_rows, now_ms)
    output_positions = [
        {"position": row.get("position"), "claimable_usd": round(position_claimable(row), 6)}
        for row in to_claim
    ]
    if dry_run or not limits.get("allow_submit", False):
        return {
            "ok": True,
            "dry_run": True,
            "would_claim": output_positions,
            "skipped": skipped,
        }

    if not to_claim:
        return {"ok": True, "claimed": 0, "claimed_usd": 0, "swapped_usd": 0, "failures": [], "skipped": skipped}

    successes = []
    failures = []
    claim_intents = []
    for row in to_claim:
        args = [
            "python3",
            "scripts/execution.py",
            "claim_fees",
            "--pool",
            str(row.get("pool")),
            "--position",
            str(row.get("position")),
            "--submit",
        ]
        state["last_claimed_ms"][str(row.get("position"))] = now_ms
        write_json(root / STATE_PATH, state)
        try:
            proc = run_command(runner, args, root, 300)
        except Exception as exc:
            failure = {"position": row.get("position"), "operation": "claim_fees", "error": type(exc).__name__}
            failures.append(failure)
            notify_error(runner, root, f"income sweep claim failed {row.get('position')}: {type(exc).__name__}")
            continue
        if result_ok(proc):
            successes.append(row)
            claim_intents.append(intent_from_proc(proc, command_text(args)))
        else:
            failure = {
                "position": row.get("position"),
                "operation": "claim_fees",
                "returncode": proc.returncode,
                "stdout_tail": (proc.stdout or "")[-240:],
                "stderr_tail": (proc.stderr or "")[-240:],
            }
            failures.append(failure)
            notify_error(runner, root, f"income sweep claim failed {row.get('position')}: rc={proc.returncode}")

    state["last_sweep_ms"] = now_ms
    write_json(root / STATE_PATH, state)

    fee_x_total = sum(max(0.0, as_float(row.get("feeX_ui"))) for row in successes)
    hype_fee_usd = sum(claimed_hype_usd(row) for row in successes)
    decimals = None
    for row in successes:
        if row.get("tokenXDecimals") is not None:
            try:
                decimals = int(row.get("tokenXDecimals"))
            except Exception:
                decimals = None
            break
    swap_intent = None
    swapped_usd = 0.0
    swap_skipped_reason = None
    if not successes or fee_x_total <= 0:
        swap_skipped_reason = "no_claimed_hype_fees"
    elif hype_fee_usd < MIN_SWAP_USD:
        swap_skipped_reason = "hype_fee_usd_below_1"
    elif decimals is None:
        swap_skipped_reason = "missing_token_x_decimals"
    else:
        raw = math.floor(fee_x_total * (10 ** decimals))
        if raw <= 0:
            swap_skipped_reason = "raw_amount_zero"
        else:
            args = [
                "python3",
                "scripts/execution.py",
                "swap",
                "--side",
                "base_to_usdc",
                "--raw-amount",
                str(raw),
                "--submit",
            ]
            try:
                proc = run_command(runner, args, root, 300)
            except Exception as exc:
                failures.append({"operation": "swap", "error": type(exc).__name__})
                notify_error(runner, root, f"income sweep swap failed: {type(exc).__name__}")
            else:
                if result_ok(proc):
                    swap_intent = intent_from_proc(proc, command_text(args))
                    swapped_usd = hype_fee_usd
                else:
                    failures.append({
                        "operation": "swap",
                        "returncode": proc.returncode,
                        "stdout_tail": (proc.stdout or "")[-240:],
                        "stderr_tail": (proc.stderr or "")[-240:],
                    })
                    notify_error(runner, root, f"income sweep swap failed: rc={proc.returncode}")

    row = build_ledger_row(
        now_ms,
        successes,
        claim_intents,
        swap_intent,
        swapped_usd,
        swap_skipped_reason,
        failures,
        root / LEDGER_PATH,
    )
    append_jsonl(root / LEDGER_PATH, row)
    return {
        "ok": True,
        "claimed": len(successes),
        "claimed_usd": row["claimed_usd"],
        "swapped_usd": row["swapped_usd"],
        "failures": failures,
        "skipped": skipped,
        "ledger_row": row,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(json.dumps(sweep(dry_run=args.dry_run), sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
