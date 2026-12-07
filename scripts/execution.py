#!/usr/bin/env python3
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERMES_ENV = Path.home() / ".hermes" / ".env"
SOL = "So11111111111111111111111111111111111111112"  # SOL is gas/reserve only.
BASE_SYMBOL = "HYPE"
BASE = "98sMhvDwXj1RQi5c5Mndm3vPe9cBqPrbLaufMXFNMh5g"
HYPE = BASE
BASE_DECIMALS = 9
QUOTE_SYMBOL = "USDC"
QUOTE = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
USDC = QUOTE
PAIR = f"{BASE_SYMBOL}/{QUOTE_SYMBOL}"
EXEC_ENV_ALLOWLIST = {
    "SOLANA_PUBLIC_KEY",
    "SOLANA_RPC_URL",
    "SOLANA_PRIVATE_KEY_BS58",
    "SOLANA_PRIVATE_KEY_BS64",
    "JUPITER_API_KEY",
}
ACTIVE_STATUSES = {
    "built",
    "intent",
    "intent_prepared",
    "building",
    "simulated_ready",
    "sending",
    "submitted",
    "partial",
    "unknown",
    "rebalance_remove_intent",
    "rebalance_remove_confirmed",
    "rebalance_add_ready",
    "rebalance_add_intent",
    "rebalance_step_pending",
}
TERMINAL_STATUSES = {"confirmed", "failed", "simulation_failed", "pre_send_failed", "completed", "expired_dropped"}
PENDING_UNKNOWN_EXPIRY_HOURS_DEFAULT = 6
MAX_FUTURE_PACKET_MS = 30_000
DEFAULT_MAX_ECON_OOR_HOURS = 2.0
DEFAULT_INVALIDATION_TRIGGER = "economically_out_of_range for more than 2 hours"
REQUIRED_TRADING_LIMITS = {
    "max_usd_per_position": (int, float),
    "emergency_stop_path": str,
    "max_data_age_seconds": int,
    "max_source_price_disagreement_bps": (int, float),
    "min_sol_fee_reserve": (int, float),
}


def load_env_file_allowlist(path=HERMES_ENV, allowlist=EXEC_ENV_ALLOWLIST):
    loaded = []
    if not path.exists():
        return loaded
    for raw in path.read_text(errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key in allowlist and key not in os.environ:
            os.environ[key] = value.strip().strip('"').strip("'")
            loaded.append(key)
    return loaded


def read_json_strict(path, expected_type=None):
    file_path = ROOT / path
    if not file_path.is_file():
        raise RuntimeError(f"missing_required_state:{path}")
    try:
        value = json.loads(file_path.read_text())
    except Exception as exc:
        raise RuntimeError(f"malformed_required_state:{path}:{type(exc).__name__}") from exc
    if expected_type is not None and not isinstance(value, expected_type):
        raise RuntimeError(f"invalid_required_state_type:{path}")
    return value


def write_json(path, data):
    file_path = ROOT / path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    temp = file_path.with_suffix(file_path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    temp.replace(file_path)


def append_jsonl(path, data):
    file_path = ROOT / path
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("a") as handle:
        handle.write(json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n")


def safe_error(value):
    text = str(value)
    for key in ("SOLANA_PRIVATE_KEY_BS58", "SOLANA_PRIVATE_KEY_BS64", "JUPITER_API_KEY"):
        secret = os.getenv(key)
        if secret:
            text = text.replace(secret, "[redacted]")
    return re.sub(r"https?://[^\s'\"/]+(?:/[^\s'\"]*)?", "[redacted-url]", text)


def fail(reason, **details):
    print(json.dumps({"ok": False, "error": safe_error(reason), **details}, indent=2, sort_keys=True))
    return 1


def validate_limits(policy):
    if not isinstance(policy, dict):
        raise RuntimeError("malformed_trading_limits:invalid_type")
    for key, expected in REQUIRED_TRADING_LIMITS.items():
        if key not in policy:
            raise RuntimeError(f"malformed_trading_limits:missing_{key}")
        value = policy[key]
        if isinstance(value, bool) or not isinstance(value, expected):
            raise RuntimeError(f"malformed_trading_limits:invalid_{key}")
    if policy["max_usd_per_position"] <= 0:
        raise RuntimeError("malformed_trading_limits:invalid_max_usd_per_position")
    if "max_total_exposure_usd" in policy and policy["max_total_exposure_usd"] is not None:
        value = policy["max_total_exposure_usd"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise RuntimeError("malformed_trading_limits:invalid_max_total_exposure_usd")
    if policy["max_data_age_seconds"] <= 0:
        raise RuntimeError("malformed_trading_limits:invalid_max_data_age_seconds")
    if policy["max_source_price_disagreement_bps"] < 0:
        raise RuntimeError("malformed_trading_limits:invalid_max_source_price_disagreement_bps")
    if policy["min_sol_fee_reserve"] < 0:
        raise RuntimeError("malformed_trading_limits:invalid_min_sol_fee_reserve")
    if "allow_submit" in policy and not isinstance(policy["allow_submit"], bool):
        raise RuntimeError("malformed_trading_limits:invalid_allow_submit")
    if "public_key_env_name" in policy and not isinstance(policy["public_key_env_name"], str):
        raise RuntimeError("malformed_trading_limits:invalid_public_key_env_name")
    if "max_pool_share_pct" in policy:
        value = policy["max_pool_share_pct"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise RuntimeError("malformed_trading_limits:invalid_max_pool_share_pct")
    if "max_position_pct_of_equity" in policy:
        value = policy["max_position_pct_of_equity"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            raise RuntimeError("malformed_trading_limits:invalid_max_position_pct_of_equity")
    if "pool_concentration_min_book_usd" in policy:
        value = policy["pool_concentration_min_book_usd"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise RuntimeError("malformed_trading_limits:invalid_pool_concentration_min_book_usd")
    if "duplicate_width_tolerance_pct" in policy:
        value = policy["duplicate_width_tolerance_pct"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise RuntimeError("malformed_trading_limits:invalid_duplicate_width_tolerance_pct")
    if "min_position_lifetime_hours" in policy:
        value = policy["min_position_lifetime_hours"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
            raise RuntimeError("malformed_trading_limits:invalid_min_position_lifetime_hours")
    return policy


def limits():
    try:
        return validate_limits(read_json_strict(Path("config/trading_limits.json"), dict))
    except RuntimeError as exc:
        if str(exc).startswith("malformed_trading_limits"):
            raise
        raise RuntimeError(f"malformed_trading_limits:{safe_error(exc)}") from exc


def packet():
    return read_json_strict(Path("state/latest_market_packet.json"), dict)


def positions():
    return read_json_strict(Path("state/open_positions.json"), list)


def pending():
    return read_json_strict(Path("state/pending_transactions.json"), list)


def save_pending(rows):
    path = Path("state/pending_transactions.json")
    write_json(path, rows)
    os.chmod(ROOT / path, 0o600)


def load_invalidation_registry():
    path = ROOT / "state/invalidation_registry.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text())
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def save_invalidation_registry(registry):
    write_json(Path("state/invalidation_registry.json"), registry)


def upsert_invalidation_registry(
    position,
    pool,
    strategy_id,
    prediction,
    invalidation_trigger=None,
    opened_ms=None,
    net_pnl_stop_pct=None,
    close_on_full_fill_below=False,
):
    if not position:
        return
    registry = load_invalidation_registry()
    prev = dict(registry.get(position) or {})
    entry = {
        "pool": pool,
        "strategy_id": strategy_id,
        "opened_ms": opened_ms or prev.get("opened_ms") or int(time.time() * 1000),
        "prediction": prediction,
        "invalidation_trigger": (invalidation_trigger or "").strip() or DEFAULT_INVALIDATION_TRIGGER,
        "max_econ_oor_hours": float(prev.get("max_econ_oor_hours") or DEFAULT_MAX_ECON_OOR_HOURS),
    }
    if prev.get("econ_oor_since_ms") is not None:
        entry["econ_oor_since_ms"] = prev["econ_oor_since_ms"]
    if net_pnl_stop_pct is not None:
        entry["net_pnl_stop_pct"] = float(net_pnl_stop_pct)
    if close_on_full_fill_below:
        entry["close_on_full_fill_below"] = True
    registry[position] = entry
    save_invalidation_registry(registry)


def remove_invalidation_registry(position):
    if not position:
        return
    registry = load_invalidation_registry()
    if position not in registry:
        return
    del registry[position]
    save_invalidation_registry(registry)


def sync_invalidation_registry_from_record(record, result=None):
    result = result or {}
    action = record.get("action")
    status = record.get("status")
    step = record.get("step")
    intent = record.get("intent") or {}
    if action == "enter" and status == "confirmed":
        position = record.get("new_position") or result.get("newPosition")
        if position:
            upsert_invalidation_registry(
                position,
                pool=record.get("pool") or intent.get("pool"),
                strategy_id=intent.get("strategyId"),
                prediction=intent.get("prediction"),
                invalidation_trigger=intent.get("invalidationTrigger"),
                net_pnl_stop_pct=intent.get("netPnlStopPct"),
                close_on_full_fill_below=bool(intent.get("closeOnFullFillBelow")),
            )
    elif action == "close" and status == "confirmed":
        remove_invalidation_registry(record.get("position"))
    elif action == "rebalance" and status == "rebalance_add_ready" and step == "add":
        remove_invalidation_registry(record.get("position"))
    elif action == "rebalance" and status == "completed":
        position = record.get("new_position") or result.get("newPosition")
        add = intent.get("rebalance_add") or {}
        if position:
            upsert_invalidation_registry(
                position,
                pool=add.get("pool") or record.get("pool"),
                strategy_id=add.get("strategyId"),
                prediction=add.get("prediction"),
                invalidation_trigger=add.get("invalidationTrigger"),
                net_pnl_stop_pct=add.get("netPnlStopPct"),
                close_on_full_fill_below=bool(add.get("closeOnFullFillBelow")),
            )


def execution_lock():
    lock_path = ROOT / "state/execution.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = lock_path.open("a+")
    os.chmod(lock_path, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        handle.close()
        raise RuntimeError("another_execution_is_in_progress") from exc
    return handle


def http_json(url, method="GET", body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers=headers or {"Content-Type": "application/json", "User-Agent": "meteora-agent/1.0"},
    )
    with urllib.request.urlopen(request, timeout=25) as response:
        return json.loads(response.read().decode())


def rpc_call(method, params):
    return http_json(
        os.getenv("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com"),
        method="POST",
        body={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
    )


def rpc_signature_status(signature):
    values = rpc_call("getSignatureStatuses", [[signature], {"searchTransactionHistory": True}])
    return (values.get("result", {}).get("value") or [None])[0]


def transaction_fee_lamports(signature):
    try:
        values = rpc_call("getTransaction", [signature, {"maxSupportedTransactionVersion": 0, "encoding": "json"}])
        fee = ((values.get("result") or {}).get("meta") or {}).get("fee")
        if isinstance(fee, bool) or fee is None:
            return None
        return int(fee)
    except Exception:
        return None


def wallet_sol_balance_lamports():
    try:
        public_key = os.getenv("SOLANA_PUBLIC_KEY")
        if not public_key:
            return None
        values = rpc_call("getBalance", [public_key])
        balance = ((values.get("result") or {}).get("value"))
        if isinstance(balance, bool) or balance is None:
            return None
        return int(balance)
    except Exception:
        return None


def archive_record(record, event="pending_terminal"):
    row = {"event": event, "action": record.get("action"), "record": record}
    for key in ("total_fee_lamports", "sol_delta_lamports"):
        if key in record:
            row[key] = record[key]
    append_jsonl(Path("logs/executions.jsonl"), row)


def confirmed_signature_count(record):
    return sum(1 for item in record.get("signatures", []) if item.get("status") == "confirmed")


def record_signature_entries(record):
    for item in record.get("signatures", []) or []:
        yield item
    for step in (record.get("step_history") or {}).values():
        for item in step.get("signatures", []) or []:
            yield item


def refresh_total_fee_lamports(record):
    total = 0
    found = False
    for item in record_signature_entries(record):
        fee = item.get("fee_lamports")
        if isinstance(fee, bool) or not isinstance(fee, int):
            continue
        total += fee
        found = True
    if found:
        record["total_fee_lamports"] = total
    return total if found else None


def fill_confirmed_signature_fees(record):
    fees = {}
    for item in record_signature_entries(record):
        signature = item.get("signature")
        if not signature or item.get("status") != "confirmed" or item.get("fee_lamports") is not None:
            continue
        if signature not in fees:
            try:
                fees[signature] = transaction_fee_lamports(signature)
            except Exception:
                fees[signature] = None
        if fees[signature] is not None:
            item["fee_lamports"] = fees[signature]


def fill_sol_delta_lamports(record):
    if isinstance(record.get("sol_delta_lamports"), int):
        return
    before = record.get("sol_balance_before_lamports")
    if isinstance(before, bool) or not isinstance(before, int):
        return
    after = wallet_sol_balance_lamports()
    if after is None:
        return
    record["sol_balance_after_lamports"] = after
    record["sol_delta_lamports"] = after - before


def capture_sol_balance_before(intent_id):
    if not intent_id:
        return
    try:
        for record in pending():
            before = record.get("sol_balance_before_lamports")
            if record.get("idempotency_key") == intent_id and not isinstance(before, bool) and isinstance(before, int):
                return
    except Exception:
        return
    balance = wallet_sol_balance_lamports()
    if balance is None:
        return
    try:
        update_intent(intent_id, sol_balance_before_lamports=balance)
    except Exception:
        pass


def reconcile_pending():
    rows = pending()
    retained = []
    for original in rows:
        record = dict(original)
        terminal_at_start = record.get("status") in TERMINAL_STATUSES
        signatures = [dict(item) for item in record.get("signatures", [])]
        if not terminal_at_start:
            for item in signatures:
                signature = item.get("signature")
                if not signature or item.get("status") in ("confirmed", "failed"):
                    continue
                status = rpc_signature_status(signature)
                item["confirmation"] = status
                if status and status.get("err"):
                    item["status"] = "failed"
                elif status and status.get("confirmationStatus") in ("confirmed", "finalized"):
                    item["status"] = "confirmed"
                elif status is None:
                    # searchTransactionHistory=True and still not found: the chain
                    # has no trace of this signature.
                    item["status"] = "not_found"
                else:
                    item["status"] = "unknown"
        record["signatures"] = signatures
        fill_confirmed_signature_fees(record)
        expected = int(record.get("transaction_count") or 0)
        confirmed = confirmed_signature_count(record)
        failed = any(item.get("status") == "failed" for item in signatures)

        if not terminal_at_start:
            if failed:
                record["status"] = "failed"
                record["manual_review_required"] = True
            elif expected and confirmed == expected and len(signatures) == expected:
                if record.get("action") == "rebalance" and record.get("step") == "remove":
                    history = dict(record.get("step_history") or {})
                    history["remove"] = {"transaction_count": expected, "signatures": signatures, "confirmed_at_ms": int(time.time() * 1000)}
                    record["step_history"] = history
                    record["status"] = "rebalance_add_ready"
                    record["step"] = "add"
                    record["remove_confirmed_at_ms"] = int(time.time() * 1000)
                    record["transaction_count"] = None
                    record["next_index"] = 0
                    record["signatures"] = []
                elif record.get("action") == "rebalance" and record.get("step") == "add":
                    history = dict(record.get("step_history") or {})
                    history["add"] = {"transaction_count": expected, "signatures": signatures, "confirmed_at_ms": int(time.time() * 1000)}
                    record["step_history"] = history
                    record["status"] = "completed"
                    record["step"] = "complete"
                else:
                    record["status"] = "confirmed"
            elif signatures:
                all_not_found = all(item.get("status") == "not_found" for item in signatures)
                expiry_hours = float(limits().get("pending_unknown_expiry_hours", PENDING_UNKNOWN_EXPIRY_HOURS_DEFAULT))
                age_ms = int(time.time() * 1000) - int(record.get("created_at_ms") or 0)
                if all_not_found and age_ms > expiry_hours * 3600 * 1000:
                    # Chain-definitive: blockhash lifetime is ~1-2 minutes; a
                    # signature absent from history hours later never landed and
                    # never can. Resolve instead of blocking forever.
                    record["status"] = "expired_dropped"
                    record["resolution"] = {
                        "kind": "expired_dropped",
                        "resolved_at_ms": int(time.time() * 1000),
                        "detail": "all signatures not found via searchTransactionHistory after expiry window; transaction can no longer land",
                        "human_review_recommended": True,
                    }
                    append_jsonl(Path("state/attention_queue.jsonl"), {
                        "kind": "pending_expired_dropped",
                        "ts_ms": int(time.time() * 1000),
                        "idempotency_key": record.get("idempotency_key"),
                        "action": record.get("action"),
                        "pool": record.get("pool"),
                        "position": record.get("position"),
                        "note": "Dropped transaction auto-resolved by reconcile; verify position/wallet state at your convenience. Trading was not paused.",
                    })
                else:
                    record["status"] = "partial" if confirmed else "unknown"
                    record["next_index"] = len(signatures)
        refresh_total_fee_lamports(record)
        if record.get("status") in ("confirmed", "completed"):
            fill_sol_delta_lamports(record)

        sync_invalidation_registry_from_record(record)
        if record.get("action") == "rebalance" and record.get("status") not in TERMINAL_STATUSES:
            retained.append(record)
        elif record.get("status") in TERMINAL_STATUSES:
            archive_record(record)
        else:
            retained.append(record)
    if retained != rows:
        save_pending(retained)
    return retained


def pool_by_addr(address):
    for pool in (packet().get("derived") or {}).get("pools") or []:
        if pool.get("pool") == address:
            return pool
    return None


def latest_base_price():
    derived = packet().get("derived") or {}
    price = derived.get("base_price_usd") or derived.get("hype_price_usd") or derived.get("sol_price_usd")
    if not price:
        raise RuntimeError("missing_live_base_price")
    return float(price)


def assert_packet_fresh(exposure_increase=False):
    policy = limits()
    current = packet()
    age_ms = int(time.time() * 1000) - int(current.get("ts_ms") or 0)
    if age_ms < -MAX_FUTURE_PACKET_MS:
        raise RuntimeError("future_dated_market_packet")
    if age_ms > int(policy.get("max_data_age_seconds", 180)) * 1000:
        raise RuntimeError("stale_or_missing_market_packet")
    derived = current.get("derived") or {}
    disagreement = derived.get("price_source_disagreement_bps")
    if disagreement is not None and disagreement > policy.get("max_source_price_disagreement_bps", 75):
        raise RuntimeError("source_disagreement_too_high")
    core_pair_errors = [
        e for e in (derived.get("pair_errors") or [])
        if not (isinstance(e, dict) and e.get("non_core"))
    ]
    if core_pair_errors:
        raise RuntimeError("wrong_pair_configured")
    if exposure_increase:
        sync = read_json_strict(Path("state/position_sync_status.json"), dict)
        if sync.get("status") != "synced":
            raise RuntimeError("chain_position_state_unknown_blocks_exposure_increase")


def nonneg_int(value, name, positive=False):
    try:
        parsed = int(value)
    except Exception as exc:
        raise RuntimeError(f"invalid_{name}") from exc
    if parsed < 0 or (positive and parsed <= 0):
        raise RuntimeError(f"invalid_{name}")
    return parsed


def valid_bps(value, name="bps", full_close=False):
    parsed = nonneg_int(value, name, positive=True)
    if parsed > 10_000 or (full_close and parsed != 10_000):
        raise RuntimeError(f"invalid_{name}")
    return parsed


def token_value(mint, raw, decimals, base_price):
    amount = nonneg_int(raw, "token_amount") / (10 ** int(decimals))
    if mint == BASE:
        return amount * base_price
    if mint == QUOTE:
        return amount
    raise RuntimeError("non_universe_mint")


def token_value_in_pool(pool_row, mint, raw, decimals, base_price):
    if mint in (BASE, QUOTE):
        return token_value(mint, raw, decimals, base_price)
    if not pool_row:
        raise RuntimeError("pool_not_in_packet")
    token_x = pool_row.get("tokenX") or {}
    token_y = pool_row.get("tokenY") or {}
    if token_y.get("mint") != QUOTE:
        raise RuntimeError("noncore_quote_not_usdc")
    if token_x.get("mint") != mint:
        raise RuntimeError("noncore_price_unavailable")
    try:
        price = float((pool_row.get("activeBin") or {}).get("price"))
    except Exception as exc:
        raise RuntimeError("noncore_price_unavailable") from exc
    if not math.isfinite(price) or price <= 0:
        raise RuntimeError("noncore_price_unavailable")
    if not isinstance(decimals, int) or isinstance(decimals, bool) or decimals < 0:
        raise RuntimeError("noncore_price_unavailable")
    amount = nonneg_int(raw, "token_amount") / (10 ** decimals)
    return amount * price


def exposure_for_enter(pool_address, total_x, total_y):
    pool = pool_by_addr(pool_address)
    if not pool:
        raise RuntimeError("pool_not_in_packet")
    if not pool.get("pair_ok"):
        token_value_in_pool(pool, pool["tokenX"]["mint"], 0, pool["tokenX"]["decimals"], latest_base_price())
        token_value_in_pool(pool, pool["tokenY"]["mint"], 0, pool["tokenY"]["decimals"], latest_base_price())
        raise RuntimeError("pool_not_verified_hype_usdc")
    amount_x = nonneg_int(total_x, "total_x_amount")
    amount_y = nonneg_int(total_y, "total_y_amount")
    if amount_x + amount_y <= 0:
        raise RuntimeError("zero_value_enter")
    price = latest_base_price()
    return token_value_in_pool(pool, pool["tokenX"]["mint"], amount_x, pool["tokenX"]["decimals"], price) + token_value_in_pool(
        pool, pool["tokenY"]["mint"], amount_y, pool["tokenY"]["decimals"], price
    )


def _position_side(total_x, total_y):
    x = int(total_x or 0)
    y = int(total_y or 0)
    if x > 0 and y > 0:
        return "two_sided"
    if x > 0:
        return "one_sided_base"
    if y > 0:
        return "one_sided_quote"
    return None


def check_pool_concentration(policy, open_positions, pool, exposure_usd):
    cap = float(policy.get("max_pool_share_pct", 60))
    if cap >= 100:
        return
    book = sum(float(row.get("value_usd") or 0) for row in open_positions)
    if book + exposure_usd < float(policy.get("pool_concentration_min_book_usd", 0)):
        return
    if book <= 0:
        return
    pool_value = sum(float(row.get("value_usd") or 0) for row in open_positions if row.get("pool") == pool)
    share_after = 100 * (pool_value + exposure_usd) / (book + exposure_usd)
    if share_after > cap:
        raise RuntimeError("pool_concentration_cap_exceeded")


def check_position_equity_share(policy, packet_derived, exposure_usd):
    if "max_position_pct_of_equity" not in policy:
        return
    try:
        wallet = packet_derived.get("wallet") or {}
        usdc = wallet.get("usdc_balance")
        base_bal = wallet.get("base_balance", wallet.get("hype_balance"))
        price = packet_derived.get("base_price_usd") or packet_derived.get("hype_price_usd") or packet_derived.get("sol_price_usd")
        positions = packet_derived.get("positions")
        if usdc is None or base_bal is None or price is None or not isinstance(positions, list):
            raise ValueError("missing_equity_input")
        price = float(price)
        if price <= 0:
            raise ValueError("missing_equity_input")
        equity = float(usdc) + float(base_bal) * price + sum(float(row.get("value_usd") or 0) for row in positions)
    except Exception as exc:
        raise RuntimeError("equity_unavailable_for_cap") from exc
    cap = float(policy["max_position_pct_of_equity"])
    if exposure_usd > cap / 100 * equity:
        raise RuntimeError("position_equity_share_exceeded")


def check_noncore_allocation(policy, packet_derived, open_positions, allowed_values, exposure_usd):
    """Cap TOTAL exposure in non-core pools (tokenX outside allowed_mints). Fail closed."""
    if "max_noncore_allocation_pct" not in policy:
        return
    try:
        wallet = packet_derived.get("wallet") or {}
        usdc = wallet.get("usdc_balance")
        base_bal = wallet.get("base_balance", wallet.get("hype_balance"))
        price = packet_derived.get("base_price_usd") or packet_derived.get("hype_price_usd") or packet_derived.get("sol_price_usd")
        positions = packet_derived.get("positions")
        if usdc is None or base_bal is None or price is None or not isinstance(positions, list):
            raise ValueError("missing_equity_input")
        price = float(price)
        if price <= 0:
            raise ValueError("missing_equity_input")
        equity = float(usdc) + float(base_bal) * price + sum(float(row.get("value_usd") or 0) for row in positions)
        noncore = sum(
            float(row.get("value_usd") or 0)
            for row in open_positions
            if row.get("tokenXMint") and row.get("tokenXMint") not in allowed_values
        )
    except Exception as exc:
        raise RuntimeError("equity_unavailable_for_noncore_cap") from exc
    cap = float(policy["max_noncore_allocation_pct"])
    if noncore + exposure_usd > cap / 100 * equity:
        raise RuntimeError("noncore_allocation_exceeded")


def check_duplicate_shape(policy, open_positions, pool, side, width_bins):
    tol = float(policy.get("duplicate_width_tolerance_pct", 20))
    if tol <= 0:
        return
    for row in open_positions:
        if row.get("pool") != pool:
            continue
        lower = row.get("lowerBinId")
        upper = row.get("upperBinId")
        if lower is None or upper is None:
            continue
        existing_width = int(upper) - int(lower) + 1
        if existing_width <= 0:
            continue
        if _position_side(row.get("totalXAmount"), row.get("totalYAmount")) != side:
            continue
        if abs(width_bins - existing_width) / existing_width <= tol / 100:
            raise RuntimeError("duplicate_position_shape")


def check_min_position_lifetime(policy, position, override_reason=None):
    override_reason = override_reason.strip() if override_reason is not None else None
    if override_reason == "":
        raise RuntimeError("invalid_override_min_lifetime")
    min_hours = policy.get("min_position_lifetime_hours")
    if min_hours is None:
        return override_reason
    min_hours = float(min_hours)
    if min_hours <= 0 or override_reason:
        return override_reason
    try:
        current = packet()
        latest_positions = (current.get("derived") or {}).get("positions") or []
        latest = next((row for row in latest_positions if row.get("position") == position), None)
    except Exception:
        # anti-churn gate, not a safety gate: unreadable packet state must not block management
        return None
    if latest and (latest.get("out_of_range") or latest.get("economically_out_of_range")):
        return None
    registry = load_invalidation_registry()
    entry = registry.get(position) if isinstance(registry.get(position), dict) else {}
    if entry.get("breached_ms") is not None:
        return None
    opened_ms = entry.get("opened_ms")
    if isinstance(opened_ms, bool) or not isinstance(opened_ms, (int, float)):
        opened_ms = None
    if opened_ms is None:
        path = ROOT / "history/position_ledger.jsonl"
        if path.is_file():
            try:
                with path.open() as handle:
                    for line in handle:
                        if not line.strip():
                            continue
                        try:
                            row = json.loads(line)
                        except Exception:
                            continue
                        if row.get("position") != position:
                            continue
                        first_seen = row.get("first_seen_ms")
                        if not isinstance(first_seen, bool) and isinstance(first_seen, (int, float)):
                            opened_ms = first_seen
                        break
            except Exception:
                opened_ms = None
    if opened_ms is None:
        return None
    age_hours = (int(time.time() * 1000) - float(opened_ms)) / 3600000.0
    if age_hours < min_hours:
        raise SystemExit(fail(
            "position_below_min_lifetime",
            age_hours=round(age_hours, 3),
            min_hours=min_hours,
            position=position,
        ))
    return None


def exposure_for_swap(side, raw_amount):
    raw = nonneg_int(raw_amount, "raw_amount", positive=True)
    return token_value(BASE if side in ("base_to_usdc", "hype_to_usdc") else QUOTE, raw, BASE_DECIMALS if side in ("base_to_usdc", "hype_to_usdc") else 6, latest_base_price())


def wallet_balance_check(raw, mint):
    wallet = (packet().get("derived") or {}).get("wallet") or {}
    sol_balance = wallet.get("sol_balance")
    if sol_balance is None:
        raise RuntimeError("missing_sol_balance")
    reserve = float(limits().get("min_sol_fee_reserve", 0.01))
    amount = nonneg_int(raw, "wallet_spend")
    if mint == SOL and float(sol_balance) - amount / 1e9 < reserve:
        raise RuntimeError("amount_violates_sol_fee_reserve")
    if mint == BASE:
        base_bal = wallet.get("base_balance", wallet.get("hype_balance"))
        if base_bal is None:
            raise RuntimeError("missing_base_balance")
        if amount / (10 ** BASE_DECIMALS) > float(base_bal):
            raise RuntimeError("amount_exceeds_base_balance")
    if mint == QUOTE:
        usdc = wallet.get("usdc_balance")
        if usdc is None:
            raise RuntimeError("missing_usdc_balance")
        if amount / 1e6 > float(usdc):
            raise RuntimeError("amount_exceeds_usdc_balance")
    if mint not in (SOL, BASE, QUOTE):
        if amount > wallet_token_balance_raw(mint):
            raise RuntimeError("amount_exceeds_token_balance")


def wallet_token_balance_raw(mint):
    public_key = os.getenv("SOLANA_PUBLIC_KEY")
    if not public_key:
        raise RuntimeError("missing_public_key")
    try:
        response = rpc_call("getTokenAccountsByOwner", [public_key, {"mint": mint}, {"encoding": "jsonParsed", "commitment": "confirmed"}])
        total = 0
        for row in ((response.get("result") or {}).get("value") or []):
            amount = (((row.get("account") or {}).get("data") or {}).get("parsed") or {}).get("info", {}).get("tokenAmount", {}).get("amount")
            total += int(amount or 0)
        return total
    except Exception as exc:
        raise RuntimeError("wallet_balance_unreadable") from exc


def position_sync_warning_for_decrease():
    sync_path = ROOT / "state/position_sync_status.json"
    try:
        sync = json.loads(sync_path.read_text())
        if not isinstance(sync, dict):
            sync = {"status": "malformed", "reason": "invalid_type"}
    except FileNotFoundError:
        sync = {"status": "missing", "reason": "missing_position_sync_status"}
    except Exception as exc:
        sync = {"status": "malformed", "reason": type(exc).__name__}
    if sync.get("status") == "synced":
        return None
    return {
        "code": "position_sync_status_not_synced",
        "status": sync.get("status"),
        "reason": sync.get("reason"),
        "message": "Position sync is not synced; close/claim may use stale local position state. This warns but does not block emergency close.",
    }


def operation_key(action, pool=None, position=None, side=None):
    scope = {"action": action, "pool": pool, "position": position, "side": side}
    return hashlib.sha256(json.dumps(scope, sort_keys=True).encode()).hexdigest()[:24]


def related_active(record, action, pool=None, position=None):
    if record.get("status") not in ACTIVE_STATUSES:
        return False
    if position and record.get("position") == position:
        return True
    if action == "swap" and record.get("action") == "swap":
        return True
    return bool(pool and record.get("pool") == pool and record.get("action") == action)


def check_common(action, exposure_usd=0, pool=None, position=None, exposure_increase=False, skip_intent_id=None):
    reconcile_pending()
    policy = limits()
    if not os.getenv(policy.get("public_key_env_name", "SOLANA_PUBLIC_KEY")):
        raise RuntimeError("missing_public_key")
    if (ROOT / policy.get("emergency_stop_path", "state/emergency_stop")).exists():
        raise RuntimeError("emergency_stop_active")
    assert_packet_fresh(exposure_increase=exposure_increase)
    selected_pool = pool_by_addr(pool) if pool else None
    if pool and (not selected_pool or not selected_pool.get("pair_ok")):
        raise RuntimeError("pool_not_verified_hype_usdc")
    open_positions = positions()
    if position and not any(row.get("position") == position and (not pool or row.get("pool") == pool) for row in open_positions):
        raise RuntimeError("position_not_found_in_synced_chain_state")
    if exposure_usd > float(policy.get("max_usd_per_position", 250)):
        raise RuntimeError("max_usd_per_position_exceeded")
    if exposure_increase and policy.get("max_total_exposure_usd") is not None:
        total = exposure_usd + sum(float(row.get("value_usd", 0)) for row in open_positions)
        if total > float(policy["max_total_exposure_usd"]):
            raise RuntimeError("max_total_exposure_exceeded")
    for record in pending():
        is_skipped = bool(skip_intent_id) and record.get("idempotency_key") == skip_intent_id
        if not is_skipped and related_active(record, action, pool, position):
            raise RuntimeError("duplicate_pending_transaction")
    sol_balance = (packet().get("derived") or {}).get("wallet", {}).get("sol_balance")
    if sol_balance is None:
        raise RuntimeError("missing_sol_balance")
    if float(sol_balance) < float(policy.get("min_sol_fee_reserve", 0.01)):
        raise RuntimeError("insufficient_sol_fee_reserve")
    return policy


def sanitized_intent(payload):
    return {key: value for key, value in payload.items() if key not in ("transaction", "pendingPath", "submit")}


def make_intent(action, payload, submit, status="intent_prepared", step=None):
    if not submit:
        return None
    pool = payload.get("pool")
    position = payload.get("position")
    key = operation_key(action, pool, position, payload.get("side"))
    rows = pending()
    if any(record.get("operation_key") == key and record.get("status") in ACTIVE_STATUSES for record in rows):
        raise RuntimeError("duplicate_pending_transaction")
    intent_id = hashlib.sha256(f"{key}:{time.time_ns()}".encode()).hexdigest()[:24]
    record = {
        "idempotency_key": intent_id,
        "operation_key": key,
        "action": action,
        "pool": pool,
        "position": position,
        "status": status,
        "step": step,
        "intent": sanitized_intent(payload),
        "transaction_count": None,
        "next_index": 0,
        "signatures": [],
        "created_at_ms": int(time.time() * 1000),
    }
    rows.append(record)
    save_pending(rows)
    return intent_id


def update_intent(intent_id, **patch):
    if not intent_id:
        return
    rows = pending()
    for index, record in enumerate(rows):
        if record.get("idempotency_key") == intent_id:
            rows[index] = {**record, **patch, "updated_at_ms": int(time.time() * 1000)}
            save_pending(rows)
            return
    raise RuntimeError("intent_not_found")


def confirmed_result_signatures(result):
    confirmed = []
    statuses = result.get("signatureStatuses") or []
    for index, entry in enumerate(result.get("signatures") or []):
        signature = entry.get("signature") if isinstance(entry, dict) else entry
        status = entry.get("status") if isinstance(entry, dict) else None
        status = statuses[index] if index < len(statuses) else status
        if signature and (status in ("confirmed", "finalized") or result.get("confirmed")):
            confirmed.append(signature)
    signature = result.get("signature")
    if signature and (result.get("confirmed") or result.get("status") in ("confirmed", "finalized")):
        confirmed.append(signature)
    return list(dict.fromkeys(confirmed))


def fees_for_confirmed_result(intent_id, signatures):
    if not signatures:
        return None
    fees = {}
    target = set(signatures)
    changed = False
    if intent_id:
        try:
            rows = pending()
            for index, record in enumerate(rows):
                if record.get("idempotency_key") != intent_id:
                    continue
                for item in record_signature_entries(record):
                    signature = item.get("signature")
                    if signature not in target or item.get("status") != "confirmed":
                        continue
                    if item.get("fee_lamports") is None:
                        fee = transaction_fee_lamports(signature)
                        if fee is not None:
                            item["fee_lamports"] = fee
                            changed = True
                    fees[signature] = item.get("fee_lamports")
                previous_total = record.get("total_fee_lamports")
                refresh_total_fee_lamports(record)
                if record.get("total_fee_lamports") != previous_total:
                    changed = True
                rows[index] = record
                if changed:
                    save_pending(rows)
                break
        except Exception:
            pass
    for signature in signatures:
        if signature not in fees:
            fees[signature] = transaction_fee_lamports(signature)
    total = 0
    found = False
    for fee in fees.values():
        if isinstance(fee, bool) or not isinstance(fee, int):
            continue
        total += fee
        found = True
    return total if found else None


def confirmed_intent_record(intent_id):
    if not intent_id:
        return None
    try:
        rows = pending()
        for index, record in enumerate(rows):
            if record.get("idempotency_key") != intent_id:
                continue
            if record.get("status") in ("confirmed", "completed"):
                before = dict(record)
                fill_sol_delta_lamports(record)
                rows[index] = record
                if record != before:
                    save_pending(rows)
            return record
    except Exception:
        return None
    return None


def run_helper(mode, payload):
    process = subprocess.run(
        ["node", str(ROOT / "scripts/execution_helper.cjs"), mode],
        input=json.dumps(payload),
        cwd=ROOT,
        env=os.environ.copy(),
        text=True,
        capture_output=True,
        timeout=180,
    )
    text = (process.stdout or "").strip()
    if process.returncode or not text:
        raise RuntimeError(safe_error(process.stderr or process.stdout or "helper_failed")[:500])
    result = json.loads(text)
    if not result.get("ok"):
        raise RuntimeError(safe_error(result.get("error", "helper_error")))
    return result


def record_result(action, result, payload):
    safe_result = {key: value for key, value in result.items() if key not in ("signedTransaction", "transaction")}
    confirmed_signatures = confirmed_result_signatures(result)
    fee_lamports = fees_for_confirmed_result(payload.get("intentId"), confirmed_signatures)
    record = confirmed_intent_record(payload.get("intentId"))
    event = {
        "event": "execution_result",
        "action": action,
        "result": safe_result,
        "submitted": bool(result.get("submitted")),
        "confirmed": bool(result.get("confirmed")),
        "intent_id": payload.get("intentId"),
        "fee_lamports": fee_lamports,
    }
    if fee_lamports is not None:
        event["total_fee_lamports"] = fee_lamports
    if record and isinstance(record.get("sol_delta_lamports"), int):
        event["sol_delta_lamports"] = record["sol_delta_lamports"]
    if action == "swap":
        quoted = result.get("quoted_out_amount", result.get("quotedOutAmount"))
        actual = result.get("actual_out_amount", result.get("actualOutAmount"))
        if quoted is not None and not isinstance(quoted, (bool, dict, list)):
            event["quoted_out_amount"] = quoted
        if actual is not None and not isinstance(actual, (bool, dict, list)):
            event["actual_out_amount"] = actual
    append_jsonl(Path("logs/executions.jsonl"), event)


def archive_terminal_intent(intent_id):
    if not intent_id:
        return
    rows = pending()
    retained = []
    for record in rows:
        if record.get("idempotency_key") == intent_id and record.get("status") in TERMINAL_STATUSES:
            archive_record(record)
        else:
            retained.append(record)
    if retained != rows:
        save_pending(retained)


def jupiter_order(input_mint, output_mint, amount, taker):
    query = urllib.parse.urlencode({"inputMint": input_mint, "outputMint": output_mint, "amount": str(amount), "taker": taker})
    errors = []
    for base in ("https://api.jup.ag/ultra/v1/order", "https://lite-api.jup.ag/ultra/v1/order"):
        headers = {"User-Agent": "meteora-agent/1.0"}
        if base.startswith("https://api.jup.ag") and os.getenv("JUPITER_API_KEY"):
            headers["x-api-key"] = os.getenv("JUPITER_API_KEY")
        try:
            return http_json(base + "?" + query, headers=headers)
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {safe_error(exc)[:120]}")
    raise RuntimeError("; ".join(errors))


def validate_jupiter_order(order, input_mint, output_mint, amount, taker):
    if order.get("errorCode") or order.get("errorMessage"):
        raise RuntimeError("jupiter_order_returned_error")
    expected = {
        "inputMint": input_mint,
        "outputMint": output_mint,
        "inAmount": str(amount),
        "taker": taker,
    }
    for key, value in expected.items():
        if str(order.get(key)) != str(value):
            raise RuntimeError(f"jupiter_order_{key}_mismatch")
    if nonneg_int(order.get("outAmount"), "jupiter_out_amount", positive=True) <= 0:
        raise RuntimeError("invalid_jupiter_out_amount")
    if not order.get("transaction") or not order.get("requestId"):
        raise RuntimeError("jupiter_order_missing_transaction_or_requestId")


def validate_bins(args):
    if args.min_bin_id is not None and args.max_bin_id is not None and args.min_bin_id >= args.max_bin_id:
        raise RuntimeError("invalid_bin_bounds")
    if args.bin_radius <= 0:
        raise RuntimeError("invalid_bin_radius")
    if args.slippage_bps < 0 or args.slippage_bps > 500:
        raise RuntimeError("invalid_slippage_bps")


def require_entry_attribution(strategy_id, prediction, submit):
    """Live exposure changes must be labeled experiments. The ledger joins on
    strategy_id; reflection grades the prediction. Dry runs pass with a warning
    so simulation stays frictionless."""
    missing = []
    if not (strategy_id or "").strip():
        missing.append("--strategy-id")
    if not (prediction or "").strip() or len((prediction or "").strip()) < 16:
        missing.append("--prediction (a falsifiable expectation, e.g. \'position fee velocity >= $0.5/h within 6h else close\')")
    if missing and submit:
        raise RuntimeError("live_entry_requires_attribution: missing " + ", ".join(missing))
    return {"attribution_warning": "missing " + ", ".join(missing)} if missing else {}


def add_enter_arguments(parser):
    parser.add_argument("--strategy-id", default="")
    parser.add_argument("--prediction", default="",
                        help="falsifiable expectation this entry is betting on; graded by reflection")
    parser.add_argument("--invalidation-trigger", default="",
                        help="explicit invalidation rule recorded for deterministic watcher enforcement")
    parser.add_argument("--pool", required=True)
    parser.add_argument("--total-x-amount", required=True)
    parser.add_argument("--total-y-amount", required=True)
    parser.add_argument("--min-bin-id", type=int)
    parser.add_argument("--max-bin-id", type=int)
    parser.add_argument("--bin-radius", type=int, default=10)
    parser.add_argument("--strategy-type", default="SpotBalanced")
    parser.add_argument("--slippage-bps", type=int, default=100)
    parser.add_argument("--net-pnl-stop-pct", type=float,
                        help="optional negative net-PnL percentage stop recorded for deterministic enforcement")
    parser.add_argument("--close-on-full-fill-below", action="store_true",
                        help="record deterministic close on full-fill below range after confirmation dwell")


def validate_price_leg_args(args):
    if args.net_pnl_stop_pct is not None:
        value = args.net_pnl_stop_pct
        if not math.isfinite(value) or value >= 0:
            raise RuntimeError("net_pnl_stop_pct_must_be_negative")


def prepare_rebalance_resume(intent_id, submit):
    rows = reconcile_pending()
    record = next((row for row in rows if row.get("idempotency_key") == intent_id), None)
    if not record or record.get("action") != "rebalance":
        raise RuntimeError("rebalance_intent_not_found")
    if record.get("status") != "rebalance_add_ready" or record.get("step") != "add":
        raise RuntimeError("rebalance_remove_not_confirmed")
    add = (record.get("intent") or {}).get("rebalance_add")
    if not add:
        raise RuntimeError("missing_rebalance_add_params")
    current_packet = packet()
    if int(current_packet.get("ts_ms") or 0) <= int(record.get("remove_confirmed_at_ms") or 0):
        raise RuntimeError("rebalance_requires_post_remove_chain_sync")
    if any(row.get("position") == record.get("position") for row in positions()):
        raise RuntimeError("old_position_still_present_after_rebalance_remove")
    exposure = exposure_for_enter(add["pool"], add["totalXAmount"], add["totalYAmount"])
    policy = check_common("rebalance_add", exposure, pool=add["pool"], exposure_increase=True, skip_intent_id=intent_id)
    open_positions = positions()
    check_pool_concentration(policy, open_positions, add["pool"], exposure)
    check_position_equity_share(policy, (packet().get("derived") or {}), exposure)
    selected_pool = pool_by_addr(add["pool"])
    wallet_balance_check(add["totalXAmount"], selected_pool["tokenX"]["mint"])
    wallet_balance_check(add["totalYAmount"], selected_pool["tokenY"]["mint"])
    payload = {
        "action": "rebalance_add", **add, "submit": bool(submit),
        "pendingPath": str(ROOT / "state/pending_transactions.json"), "intentId": intent_id,
    }
    if submit:
        update_intent(intent_id, status="rebalance_add_intent", step="add")
    return payload


def execute_with_intent(mode, action, payload, intent_id):
    if payload.get("submit"):
        capture_sol_balance_before(intent_id)
    try:
        result = run_helper(mode, payload)
    except Exception as exc:
        if intent_id:
            record = next((row for row in pending() if row.get("idempotency_key") == intent_id), None)
            if record and record.get("action") == "rebalance" and record.get("step") == "add" and not record.get("signatures"):
                update_intent(intent_id, status="rebalance_add_ready", step="add", last_add_error=safe_error(exc), manual_review_required=False)
            elif record and not record.get("signatures"):
                update_intent(intent_id, status="pre_send_failed")
                archive_terminal_intent(intent_id)
            elif record:
                update_intent(intent_id, status="unknown", manual_review_required=True)
        raise
    if payload.get("positionSyncWarning"):
        result.setdefault("warnings", []).append(payload["positionSyncWarning"])
    record_result(action, result, payload)
    if intent_id:
        record = next((row for row in pending() if row.get("idempotency_key") == intent_id), None)
        if record:
            sync_invalidation_registry_from_record(record, result)
    archive_terminal_intent(intent_id)
    return result


def main():
    load_env_file_allowlist()
    lock_handle = execution_lock()
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("no_action")
    commands.add_parser("hold")
    commands.add_parser("reconcile")
    swap = commands.add_parser("swap")
    # Non-core swap sides are deliberately unsupported pending a dedicated executor work item.
    swap.add_argument("--side", choices=["base_to_usdc", "usdc_to_base", "hype_to_usdc", "usdc_to_hype"], required=True)
    swap.add_argument("--raw-amount", required=True)
    swap.add_argument("--submit", action="store_true")
    enter = commands.add_parser("enter")
    add_enter_arguments(enter)
    enter.add_argument("--submit", action="store_true")
    close = commands.add_parser("close")
    close.add_argument("--pool", required=True)
    close.add_argument("--position", required=True)
    close.add_argument("--bps", default="10000")
    close.add_argument("--override-min-lifetime")
    close.add_argument("--submit", action="store_true")
    rebalance = commands.add_parser("rebalance")
    add_enter_arguments(rebalance)
    rebalance.add_argument("--position", required=True)
    rebalance.add_argument("--remove-bps", default="10000")
    rebalance.add_argument("--override-min-lifetime")
    rebalance.add_argument("--submit", action="store_true")
    resume = commands.add_parser("rebalance_resume")
    resume.add_argument("--intent-id", required=True)
    resume.add_argument("--submit", action="store_true")
    claim = commands.add_parser("claim_fees")
    claim.add_argument("--pool", required=True)
    claim.add_argument("--position", required=True)
    claim.add_argument("--submit", action="store_true")
    args = parser.parse_args()

    try:
        if args.action in ("no_action", "hold"):
            print(json.dumps({"ok": True, "action": args.action}))
            return
        if args.action == "reconcile":
            rows = reconcile_pending()
            print(json.dumps({"ok": True, "action": "reconcile", "pending": rows}, indent=2, sort_keys=True))
            return
        policy = limits()
        if getattr(args, "submit", False) and not policy.get("allow_submit", False):
            raise RuntimeError("submission_disabled_by_trading_limits")

        if args.action == "swap":
            raw = nonneg_int(args.raw_amount, "raw_amount", positive=True)
            exposure = exposure_for_swap(args.side, raw)
            check_common("swap", exposure, exposure_increase=False)
            input_mint = BASE if args.side in ("base_to_usdc", "hype_to_usdc") else QUOTE
            output_mint = QUOTE if args.side in ("base_to_usdc", "hype_to_usdc") else BASE
            wallet_balance_check(raw, input_mint)
            taker = os.getenv(policy.get("public_key_env_name", "SOLANA_PUBLIC_KEY"))
            order = jupiter_order(input_mint, output_mint, raw, taker)
            validate_jupiter_order(order, input_mint, output_mint, raw, taker)
            intent_payload = {"action": "swap", "side": args.side, "raw_amount": raw, "requestId": order["requestId"]}
            intent_id = make_intent("swap", intent_payload, args.submit)
            payload = {
                **intent_payload,
                "transaction": order["transaction"],
                "submit": bool(args.submit),
                "pendingPath": str(ROOT / "state/pending_transactions.json"),
                "intentId": intent_id,
            }
            result = execute_with_intent("jupiter", "swap", payload, intent_id)
            result["exposure_usd"] = exposure
            print(json.dumps(result, indent=2, sort_keys=True))
            return

        if args.action == "enter":
            attribution_note = require_entry_attribution(args.strategy_id, args.prediction, bool(args.submit))
            validate_price_leg_args(args)
            validate_bins(args)
            total_x = nonneg_int(args.total_x_amount, "total_x_amount")
            total_y = nonneg_int(args.total_y_amount, "total_y_amount")
            exposure = exposure_for_enter(args.pool, total_x, total_y)
            check_common("enter", exposure, pool=args.pool, exposure_increase=True)
            open_positions = positions()
            side = _position_side(total_x, total_y)
            if args.min_bin_id is not None and args.max_bin_id is not None:
                width = args.max_bin_id - args.min_bin_id + 1
            else:
                width = 2 * args.bin_radius + 1
            check_pool_concentration(policy, open_positions, args.pool, exposure)
            check_position_equity_share(policy, (packet().get("derived") or {}), exposure)
            check_duplicate_shape(policy, open_positions, args.pool, side, width)
            pool = pool_by_addr(args.pool)
            token_safety_hash = None
            allowed_mints = (policy.get("universe") or {}).get("allowed_mints") or {}
            allowed_values = set(allowed_mints.values()) if isinstance(allowed_mints, dict) else set()
            token_x_mint = pool["tokenX"]["mint"]
            if token_x_mint not in allowed_values and token_x_mint != QUOTE:
                try:
                    from scripts import token_safety
                except ImportError:
                    import token_safety
                verdict = token_safety.evaluate_token(token_x_mint)
                if not verdict["passed"]:
                    raise RuntimeError(f"token_safety_gate_failed:{','.join(verdict['reasons'][:3])}")
                token_safety_hash = verdict["report_hash"]
                check_noncore_allocation(policy, (packet().get("derived") or {}), open_positions, allowed_values, exposure)
            wallet_balance_check(total_x, pool["tokenX"]["mint"])
            wallet_balance_check(total_y, pool["tokenY"]["mint"])
            payload = {
                "action": "enter", "pool": args.pool, "totalXAmount": str(total_x), "totalYAmount": str(total_y),
                "minBinId": args.min_bin_id, "maxBinId": args.max_bin_id, "binRadius": args.bin_radius,
                "strategyType": args.strategy_type, "slippageBps": args.slippage_bps, "submit": bool(args.submit),
                "strategyId": (args.strategy_id or "").strip() or None,
                "prediction": (args.prediction or "").strip() or None,
                "invalidationTrigger": (args.invalidation_trigger or "").strip() or None,
                "pendingPath": str(ROOT / "state/pending_transactions.json"),
            }
            if token_safety_hash:
                payload["tokenSafetyReportHash"] = token_safety_hash
            if args.net_pnl_stop_pct is not None:
                payload["netPnlStopPct"] = args.net_pnl_stop_pct
            if args.close_on_full_fill_below:
                payload["closeOnFullFillBelow"] = True
            if attribution_note:
                payload["attributionWarning"] = attribution_note["attribution_warning"]
            intent_id = make_intent("enter", payload, args.submit)

        elif args.action == "close":
            valid_bps(args.bps, full_close=True)
            check_common("close", pool=args.pool, position=args.position)
            min_lifetime_override = check_min_position_lifetime(policy, args.position, args.override_min_lifetime)
            payload = {"action": "close", "pool": args.pool, "position": args.position, "bps": "10000", "submit": bool(args.submit), "pendingPath": str(ROOT / "state/pending_transactions.json")}
            if min_lifetime_override:
                payload["overrideMinLifetimeReason"] = min_lifetime_override
            warning = position_sync_warning_for_decrease()
            if warning:
                payload["positionSyncWarning"] = warning
            intent_id = make_intent("close", payload, args.submit)

        elif args.action == "claim_fees":
            check_common("claim_fees", pool=args.pool, position=args.position)
            payload = {"action": "claim_fees", "pool": args.pool, "position": args.position, "submit": bool(args.submit), "pendingPath": str(ROOT / "state/pending_transactions.json")}
            warning = position_sync_warning_for_decrease()
            if warning:
                payload["positionSyncWarning"] = warning
            intent_id = make_intent("claim_fees", payload, args.submit)

        elif args.action == "rebalance":
            require_entry_attribution(args.strategy_id, args.prediction, bool(args.submit))
            validate_price_leg_args(args)
            if valid_bps(args.remove_bps, "remove_bps", full_close=True) != 10_000:
                raise RuntimeError("rebalance_requires_full_close")
            validate_bins(args)
            total_x = nonneg_int(args.total_x_amount, "total_x_amount")
            total_y = nonneg_int(args.total_y_amount, "total_y_amount")
            exposure = exposure_for_enter(args.pool, total_x, total_y)
            check_common("rebalance", pool=args.pool, position=args.position)
            min_lifetime_override = check_min_position_lifetime(policy, args.position, args.override_min_lifetime)
            if exposure > float(policy.get("max_usd_per_position", 250)):
                raise RuntimeError("max_usd_per_position_exceeded")
            add = {
                "pool": args.pool, "totalXAmount": str(total_x), "totalYAmount": str(total_y),
                "strategyId": (args.strategy_id or "").strip() or None,
                "prediction": (args.prediction or "").strip() or None,
                "invalidationTrigger": (args.invalidation_trigger or "").strip() or None,
                "minBinId": args.min_bin_id, "maxBinId": args.max_bin_id, "binRadius": args.bin_radius,
                "strategyType": args.strategy_type, "slippageBps": args.slippage_bps,
            }
            if args.net_pnl_stop_pct is not None:
                add["netPnlStopPct"] = args.net_pnl_stop_pct
            if args.close_on_full_fill_below:
                add["closeOnFullFillBelow"] = True
            payload = {
                "action": "rebalance", "pool": args.pool, "position": args.position, "removeBps": "10000",
                "rebalance_add": add, "optional_swap": "not_automatic", "submit": bool(args.submit),
                "pendingPath": str(ROOT / "state/pending_transactions.json"),
            }
            if min_lifetime_override:
                payload["overrideMinLifetimeReason"] = min_lifetime_override
            intent_id = make_intent("rebalance", payload, args.submit, status="rebalance_remove_intent", step="remove")

        elif args.action == "rebalance_resume":
            payload = prepare_rebalance_resume(args.intent_id, args.submit)
            intent_id = args.intent_id
        else:
            raise RuntimeError("unsupported_action")

        payload["intentId"] = intent_id
        result = execute_with_intent("dlmm", args.action, payload, intent_id)
        print(json.dumps(result, indent=2, sort_keys=True))
    except Exception as exc:
        raise SystemExit(fail(str(exc)))
    finally:
        lock_handle.close()


if __name__ == "__main__":
    main()
