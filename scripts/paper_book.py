#!/usr/bin/env python3
"""Shadow-grade scanner-qualified pools in a paper book (no capital at risk)."""
from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WATCHLIST_PATH = ROOT / "research" / "midcap_watchlist.json"
BOOK_PATH = ROOT / "research" / "paper_book.jsonl"
SUMMARY_PATH = ROOT / "research" / "paper_summary.json"
CONFIG_PATH = ROOT / "config" / "midcap_scan.json"
METEORA_PAIR_URL = "https://dlmm.datapi.meteora.ag/pools/"
USER_AGENT = "meteora-agent/1.0"

HOUR_MS = 3600 * 1000
DAY_MS = 24 * HOUR_MS
OPEN_MAX_AGE_MS = 96 * HOUR_MS
MAX_OPEN = 20
SIZE_USD = 150
QUALIFIED_FIELDS = (
    "mint",
    "symbol",
    "mcap",
    "pool",
    "bin_step",
    "base_fee_pct",
    "tvl_usd",
    "fees_24h",
)
GRADE_HORIZONS = (24, 72)
WINDOW_HOURS = {
    "30m": 0.5,
    "1h": 1.0,
    "2h": 2.0,
    "4h": 4.0,
    "12h": 12.0,
    "24h": 24.0,
}


def http_json(url, timeout=12, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def default_pool_fetcher(pool_address: str):
    return http_json(METEORA_PAIR_URL + pool_address)


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text()) if path.exists() else default
    except Exception:
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, path)


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")


def iter_jsonl(path: Path):
    if not path.exists():
        return
    with path.open() as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if isinstance(row, dict):
                yield row


def number(value, default=0.0):
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def pool_projection(pool: dict) -> float | None:
    # dlmm.datapi.meteora.ag/pools/<address>: liquidity under `tvl`,
    # windowed USD fees under `fees` keyed "30m","1h","2h","4h","12h","24h".
    fees_obj = pool.get("fees") if isinstance(pool.get("fees"), dict) else {}
    projections = {}
    liquidity = number(pool.get("tvl"))
    for name, hours in WINDOW_HOURS.items():
        fee_value = number(fees_obj.get(name), None)
        if fee_value is None or liquidity <= 0:
            continue
        projections[name] = fee_value / liquidity * (24.0 / hours) * 100.0
    if not projections:
        return None
    return min(projections.values())


def exit_fee_tvl_pct_day(config_path: Path = CONFIG_PATH) -> float:
    cfg = read_json(config_path, {})
    val = cfg.get("exit_fee_tvl_pct_day")
    return number(val, 1.0) if val is not None else 1.0


def paper_fees_usd_est(size_usd: float, entry_proj: float, current_proj: float, horizon_h: int) -> float:
    # Crude linear blend of entry/current yield over the grade horizon; not mark-to-market.
    mean_proj = (entry_proj + current_proj) / 2.0
    return size_usd * mean_proj / 100.0 * (horizon_h / 24.0)


def scan_book_state(book_path: Path, now_ms: int):
    grade_keys: set[tuple[str, int, int]] = set()
    opens: dict[tuple[str, int], dict] = {}
    final_graded: set[tuple[str, int]] = set()
    grades_24h: list[dict] = []
    grades_72h: list[dict] = []

    for row in iter_jsonl(book_path):
        kind = row.get("kind")
        if kind == "open":
            pool = row.get("pool")
            ts = row.get("ts_ms")
            if isinstance(pool, str) and isinstance(ts, int):
                opens[(pool, ts)] = row
        elif kind == "grade":
            pool = row.get("pool")
            opened_ts = row.get("opened_ts_ms")
            horizon = row.get("horizon_h")
            if not (isinstance(pool, str) and isinstance(opened_ts, int) and horizon in GRADE_HORIZONS):
                continue
            grade_keys.add((pool, opened_ts, horizon))
            if horizon == 72:
                final_graded.add((pool, opened_ts))
            bucket = grades_24h if horizon == 24 else grades_72h
            bucket.append(row)

    active_opens: dict[tuple[str, int], dict] = {}
    active_pools: set[str] = set()
    for key, row in opens.items():
        pool, opened_ts = key
        if key in final_graded:
            continue
        if now_ms - opened_ts >= OPEN_MAX_AGE_MS:
            continue
        active_opens[key] = row
        active_pools.add(pool)

    return {
        "grade_keys": grade_keys,
        "active_opens": active_opens,
        "active_pools": active_pools,
        "grades_24h": grades_24h,
        "grades_72h": grades_72h,
    }


def open_row(qualified: dict, ts_ms: int) -> dict:
    row = {"kind": "open", "ts_ms": ts_ms}
    for field in QUALIFIED_FIELDS:
        row[field] = qualified.get(field)
    row["size_usd"] = SIZE_USD
    row["entry_projected_fee_tvl_pct_day"] = qualified.get("projected_fee_tvl_pct_day")
    return row


def grade_row(
    pool: str,
    opened_ts_ms: int,
    horizon_h: int,
    ts_ms: int,
    entry_proj: float,
    size_usd: float,
    pool_data: dict | None,
    exit_bar: float,
    fetch_error: bool = False,
) -> dict:
    base = {
        "kind": "grade",
        "pool": pool,
        "opened_ts_ms": opened_ts_ms,
        "horizon_h": horizon_h,
        "ts_ms": ts_ms,
        "notes": [],
    }
    if fetch_error or pool_data is None:
        base["error"] = "pool_fetch_failed"
        base["still_above_exit_bar"] = None
        return base
    current = pool_projection(pool_data)
    if current is None:
        base["error"] = "pool_fetch_failed"
        base["still_above_exit_bar"] = None
        return base
    base["current_projected_fee_tvl_pct_day"] = current
    base["still_above_exit_bar"] = current >= exit_bar
    base["paper_fees_usd_est"] = paper_fees_usd_est(size_usd, entry_proj, current, horizon_h)
    return base


def precision(grades: list[dict]) -> float | None:
    scored = [row for row in grades if isinstance(row.get("still_above_exit_bar"), bool)]
    if not scored:
        return None
    hits = sum(1 for row in scored if row["still_above_exit_bar"])
    return hits / len(scored)


def build_summary(now_ms: int, state: dict, new_grades_24h: list[dict], new_grades_72h: list[dict]) -> dict:
    grades_24h = state["grades_24h"] + new_grades_24h
    grades_72h = state["grades_72h"] + new_grades_72h
    fees_24h = [
        row["paper_fees_usd_est"]
        for row in grades_24h
        if isinstance(row.get("paper_fees_usd_est"), (int, float))
    ]
    return {
        "generated_at_ms": now_ms,
        "open_count": len(state["active_opens"]),
        "graded_24h": len(grades_24h),
        "precision_24h": precision(grades_24h),
        "graded_72h": len(grades_72h),
        "precision_72h": precision(grades_72h),
        "avg_paper_fees_usd_24h": (sum(fees_24h) / len(fees_24h)) if fees_24h else None,
    }


def run_once(
    now_ms: int | None = None,
    watchlist_path: Path | None = None,
    book_path: Path | None = None,
    summary_path: Path | None = None,
    config_path: Path | None = None,
    pool_fetcher=None,
) -> dict:
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    watchlist_path = WATCHLIST_PATH if watchlist_path is None else watchlist_path
    book_path = BOOK_PATH if book_path is None else book_path
    summary_path = SUMMARY_PATH if summary_path is None else summary_path
    config_path = CONFIG_PATH if config_path is None else config_path
    pool_fetcher = default_pool_fetcher if pool_fetcher is None else pool_fetcher

    if not watchlist_path.exists():
        result = {"ok": True, "reason": "no_watchlist"}
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return result

    watchlist = read_json(watchlist_path, {})
    qualified = [row for row in (watchlist.get("qualified") or []) if isinstance(row, dict)]
    state = scan_book_state(book_path, now_ms)
    exit_bar = exit_fee_tvl_pct_day(config_path)

    opened = 0
    skipped_max = 0
    open_count = len(state["active_opens"])

    for row in qualified:
        pool = row.get("pool")
        if not isinstance(pool, str) or not pool:
            continue
        if pool in state["active_pools"]:
            continue
        if open_count >= MAX_OPEN:
            skipped_max += 1
            continue
        open_entry = open_row(row, now_ms)
        append_jsonl(book_path, open_entry)
        key = (pool, now_ms)
        state["active_opens"][key] = open_entry
        state["active_pools"].add(pool)
        open_count += 1
        opened += 1

    new_grades_24h: list[dict] = []
    new_grades_72h: list[dict] = []
    graded_24h = 0
    graded_72h = 0
    grade_errors = 0

    for (pool, opened_ts_ms), open_entry in state["active_opens"].items():
        age_h = (now_ms - opened_ts_ms) / HOUR_MS
        entry_proj = number(open_entry.get("entry_projected_fee_tvl_pct_day"))
        size_usd = number(open_entry.get("size_usd"), SIZE_USD)
        for horizon_h in GRADE_HORIZONS:
            if age_h < horizon_h:
                continue
            key = (pool, opened_ts_ms, horizon_h)
            if key in state["grade_keys"]:
                continue
            pool_data = None
            fetch_error = False
            try:
                pool_data = pool_fetcher(pool)
            except Exception:
                fetch_error = True
                grade_errors += 1
            grade = grade_row(
                pool,
                opened_ts_ms,
                horizon_h,
                now_ms,
                entry_proj,
                size_usd,
                pool_data,
                exit_bar,
                fetch_error=fetch_error,
            )
            append_jsonl(book_path, grade)
            state["grade_keys"].add(key)
            if horizon_h == 24:
                new_grades_24h.append(grade)
                graded_24h += 1
            else:
                new_grades_72h.append(grade)
                graded_72h += 1

    summary = build_summary(now_ms, state, new_grades_24h, new_grades_72h)
    write_json(summary_path, summary)

    result = {
        "ok": True,
        "opened": opened,
        "skipped_max": skipped_max,
        "graded_24h": graded_24h,
        "graded_72h": graded_72h,
        "grade_errors": grade_errors,
        "open_count": summary["open_count"],
    }
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--watchlist", default="research/midcap_watchlist.json")
    ap.add_argument("--book", default="research/paper_book.jsonl")
    ap.add_argument("--summary", default="research/paper_summary.json")
    ap.add_argument("--config", default="config/midcap_scan.json")
    args = ap.parse_args()
    run_once(
        watchlist_path=ROOT / args.watchlist,
        book_path=ROOT / args.book,
        summary_path=ROOT / args.summary,
        config_path=ROOT / args.config,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
