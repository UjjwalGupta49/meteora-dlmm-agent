#!/usr/bin/env python3
"""Research-only mid-cap scanner for Meteora DLMM candidates."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
import json
import os
import resource
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "midcap_scan.json"
TRADING_LIMITS_PATH = ROOT / "config" / "trading_limits.json"
POOLS_CONFIG_PATH = ROOT / "config" / "pools.json"
OPEN_POSITIONS_PATH = ROOT / "state" / "open_positions.json"
WATCHLIST_PATH = ROOT / "research" / "midcap_watchlist.json"
SCAN_ARCHIVE_PATH = ROOT / "research" / "midcap_scans.jsonl"
RECOMMENDATIONS_PATH = ROOT / "research" / "trade_recommendations.jsonl"

TOP_TRADED_URL = "https://lite-api.jup.ag/tokens/v2/toptraded/24h"
TOP_ORGANIC_URL = "https://lite-api.jup.ag/tokens/v2/toporganicscore/24h"
METEORA_POOLS_URL = "https://dlmm-api.meteora.ag/pair/all_with_pagination"
JUP_QUOTE_URL = "https://lite-api.jup.ag/swap/v1/quote"
USER_AGENT = "meteora-agent/1.0"

SOL_MINT = "So11111111111111111111111111111111111111112"
DEFAULT_MIN_AGE_HOURS = 12
DEFAULT_MIN_MCAP_USD = 1_000_000
USDC_DECIMALS = 6
METEORA_PAGE_LIMIT = 100
METEORA_MAX_PAGES = 200
QUOTE_SLIPPAGE_BPS = 50
RECOMMENDATION_TTL_MS = 6 * 60 * 60 * 1000
JSONL_TAIL_LIMIT = 500
REJECT_SAMPLE_LIMIT = 20
STDOUT_ERROR_LIMIT = 240
NOTE = "Research output. Entries flow through executor gates + token_safety at execution."
WINDOW_HOURS = {
    "min_30": 0.5,
    "hour_1": 1.0,
    "hour_4": 4.0,
    "hour_12": 12.0,
    "hour_24": 24.0,
}


def http_json(url, timeout=12, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default
    except json.JSONDecodeError:
        return default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, path)


def append_jsonl(path: Path, row) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")


def now_ms() -> int:
    return int(time.time() * 1000)


def number(value, default=0.0):
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def integer(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def reject(rejects, mint, stage, reason):
    rejects.append({"mint": mint, "stage": stage, "reason": reason})


def load_config(path: Path = CONFIG_PATH):
    return read_json(path, {})


def load_trading_limits(path: Path = TRADING_LIMITS_PATH):
    return read_json(path, {})


def universe_mints(limits):
    universe = limits.get("universe") or {}
    allowed = universe.get("allowed_mints") or {}
    return {mint for mint in allowed.values() if isinstance(mint, str) and mint}


def quote_mints(limits):
    universe = limits.get("universe") or {}
    gas = universe.get("gas_reserve_mint") or {}
    allowed = universe.get("allowed_mints") or {}
    mints = {allowed.get("USDC"), gas.get("SOL"), SOL_MINT}
    return {mint for mint in mints if isinstance(mint, str) and mint}


def usdc_mint(limits):
    return ((limits.get("universe") or {}).get("allowed_mints") or {}).get("USDC")


def token_safety_bars(limits):
    cfg = limits.get("token_safety") or {}
    return {
        "min_age_hours": number(cfg.get("min_age_hours"), DEFAULT_MIN_AGE_HOURS),
        "min_mcap_usd": number(cfg.get("min_mcap_usd"), DEFAULT_MIN_MCAP_USD),
    }


def parse_created_at_ms(value):
    if isinstance(value, (int, float)):
        return int(value if value > 10_000_000_000 else value * 1000)
    if not isinstance(value, str) or not value:
        return None
    try:
        return parse_created_at_ms(float(value))
    except ValueError:
        pass
    text = value.replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(text).timestamp() * 1000)
    except ValueError:
        return None


def token_id(token):
    return token.get("id") or token.get("address") or token.get("mint")


def token_symbol(token):
    return token.get("symbol") or token.get("name") or token_id(token)


def token_mcap(token):
    return number(token.get("mcap", token.get("marketCap")), 0.0)


def fetch_intake_tokens(http=http_json):
    rows = []
    for url in (TOP_TRADED_URL, TOP_ORGANIC_URL):
        data = http(url)
        if isinstance(data, list):
            rows.extend(row for row in data if isinstance(row, dict))
    return rows


def stage0_intake(tokens, limits, ts_ms=None):
    ts_ms = ts_ms if ts_ms is not None else now_ms()
    seen, out, rejects = set(), [], []
    core_mints = universe_mints(limits)
    bars = token_safety_bars(limits)
    for token in tokens or []:
        mint = token_id(token)
        if not isinstance(mint, str) or not mint or mint in seen:
            continue
        seen.add(mint)
        if mint in core_mints:
            reject(rejects, mint, "intake", "core_mint")
            continue
        created_at = parse_created_at_ms((token.get("firstPool") or {}).get("createdAt"))
        if created_at is None or ts_ms - created_at < bars["min_age_hours"] * 60 * 60 * 1000:
            reject(rejects, mint, "intake", "too_young")
            continue
        if token_mcap(token) < bars["min_mcap_usd"]:
            reject(rejects, mint, "intake", "low_mcap")
            continue
        out.append(token)
    return out, rejects


def stage1_flow(tokens, config):
    out, rejects = [], []
    min_volume = number(config.get("min_organic_volume_24h_usd"))
    min_traders = number(config.get("min_traders_24h"))
    max_change = number(config.get("max_abs_price_change_24h_pct"))
    ratio_lo, ratio_hi = [number(v) for v in config.get("buy_sell_ratio_band", [0, 0])]
    for token in tokens:
        mint = token_id(token)
        stats = token.get("stats24h") or {}
        buy = number(stats.get("buyOrganicVolume"))
        sell = number(stats.get("sellOrganicVolume"))
        label = stats.get("organicScoreLabel")
        traders = number(stats.get("numTraders"))
        price_change = number(stats.get("priceChange"))
        passed = True
        if buy + sell < min_volume:
            reject(rejects, mint, "flow", "low_organic_volume")
            passed = False
        if label not in ("medium", "high"):
            reject(rejects, mint, "flow", "organic_score_label")
            passed = False
        if sell == 0 or not (ratio_lo <= buy / sell <= ratio_hi):
            reject(rejects, mint, "flow", "buy_sell_ratio")
            passed = False
        if traders < min_traders:
            reject(rejects, mint, "flow", "low_traders")
            passed = False
        if abs(price_change) > max_change:
            reject(rejects, mint, "flow", "price_change")
            passed = False
        if passed:
            out.append(token)
    return out, rejects


def import_token_evaluator():
    try:
        from scripts.token_safety import evaluate_token
    except Exception:
        return None
    return evaluate_token


def stage2_safety(tokens, evaluator=None, http=None, ts_ms=None, config=None):
    evaluator = evaluator if evaluator is not None else import_token_evaluator()
    rejects, notes = [], []
    if evaluator is None:
        notes.append("safety_gate_unavailable")
        for token in tokens:
            token["safety"] = {"passed": False, "reasons": ["gate_unavailable"], "report_hash": None}
            reject(rejects, token_id(token), "safety", "gate_unavailable")
        return [], rejects, notes
    out = []
    for token in tokens:
        mint = token_id(token)
        try:
            report = evaluator(mint, http=http, now_ms=ts_ms, config=config)
        except Exception as exc:
            report = {"passed": False, "reasons": [type(exc).__name__], "report_hash": None}
        token["safety"] = report
        if report.get("passed") is True:
            out.append(token)
        else:
            reasons = report.get("reasons") or ["failed"]
            for reason in reasons:
                reject(rejects, mint, "safety", str(reason))
    return out, rejects, notes


class PoolScanStats:
    def __init__(self):
        self.max_intermediate_len = 0
        self.pages = 0

    def record(self, kept_count):
        self.pages += 1
        self.max_intermediate_len = max(self.max_intermediate_len, kept_count)


def meteora_page_url(page):
    return METEORA_POOLS_URL + "?" + urlencode({"page": page, "limit": METEORA_PAGE_LIMIT})


def default_pool_fetcher(page):
    return http_json(meteora_page_url(page))


def page_rows_and_more(data, page):
    if isinstance(data, list):
        return data, bool(data)
    if not isinstance(data, dict):
        return [], False
    rows = data.get("data") or data.get("pairs") or data.get("pools") or []
    pagination = data.get("pagination") or {}
    if "has_next_page" in data:
        more = bool(data.get("has_next_page"))
    elif "hasMore" in data:
        more = bool(data.get("hasMore"))
    elif "has_next_page" in pagination:
        more = bool(pagination.get("has_next_page"))
    elif "total_pages" in pagination:
        more = page < integer(pagination.get("total_pages"))
    elif "totalPages" in data:
        more = page < integer(data.get("totalPages"))
    else:
        more = bool(rows)
    return rows if isinstance(rows, list) else [], more


def pool_address(pool):
    return pool.get("address") or pool.get("pool_address") or pool.get("pairAddress")


def pool_hidden(pool):
    return any(bool(pool.get(key)) for key in ("blacklisted", "hidden", "is_blacklisted", "is_hidden"))


def pool_token_mint(pool, candidate_mints, allowed_quote_mints):
    x, y = pool.get("mint_x"), pool.get("mint_y")
    if x in candidate_mints and y in allowed_quote_mints:
        return x
    if y in candidate_mints and x in allowed_quote_mints:
        return y
    return None


def extract_pool_fee_windows(pool):
    fees_obj = pool.get("fees") if isinstance(pool.get("fees"), dict) else {}
    values, projections = {}, {}
    liquidity = number(pool.get("liquidity"))
    for name, hours in WINDOW_HOURS.items():
        value = fees_obj.get(name)
        if value is None:
            value = pool.get("fees_" + name)
        if value is None:
            continue
        fee_value = number(value, None)
        if fee_value is None or liquidity <= 0:
            continue
        values[name] = fee_value
        projections[name] = fee_value / liquidity * (24.0 / hours) * 100.0
    windows_partial = len(values) != len(WINDOW_HOURS)
    if not projections and pool.get("fees_24h") is not None and liquidity > 0:
        fee_value = number(pool.get("fees_24h"))
        values["hour_24"] = fee_value
        projections["hour_24"] = fee_value / liquidity * 100.0
        windows_partial = True
    return values, projections, windows_partial


def pool_projection(pool):
    _values, projections, windows_partial = extract_pool_fee_windows(pool)
    if not projections:
        return None
    projected = min(projections.values())
    acceleration = projections.get("hour_1") is not None and projections.get("hour_24") is not None and projections["hour_1"] >= projections["hour_24"]
    return projected, acceleration, windows_partial


def build_pool_candidate(token, pool, config):
    projection = pool_projection(pool)
    if projection is None:
        return None
    projected, acceleration, windows_partial = projection
    mint = token_id(token)
    return {
        "mint": mint,
        "symbol": token_symbol(token),
        "mcap": token_mcap(token),
        "pool": pool_address(pool),
        "bin_step": integer(pool.get("bin_step")),
        "base_fee_pct": number(pool.get("base_fee_percentage")),
        "tvl_usd": number(pool.get("liquidity")),
        "fees_24h": number(pool.get("fees_24h")),
        "trade_volume_24h": number(pool.get("trade_volume_24h")),
        "projected_fee_tvl_pct_day": projected,
        "acceleration": acceleration,
        "price_impact_bps": None,
        "safety_report_hash": (token.get("safety") or {}).get("report_hash"),
        "windows_partial": windows_partial,
    }


def pool_rejection_reason(pool, config):
    tvl_lo, tvl_hi = [number(v) for v in config.get("pool_tvl_band_usd", [0, 0])]
    bin_lo, bin_hi = [number(v) for v in config.get("bin_step_band", [0, 0])]
    fee_lo, fee_hi = [number(v) for v in config.get("base_fee_band_pct", [0, 0])]
    if pool_hidden(pool):
        return "hidden_or_blacklisted"
    if not (tvl_lo <= number(pool.get("liquidity")) <= tvl_hi):
        return "pool_tvl"
    if not (bin_lo <= integer(pool.get("bin_step")) <= bin_hi):
        return "bin_step"
    if not (fee_lo <= number(pool.get("base_fee_percentage")) <= fee_hi):
        return "base_fee"
    if number(pool.get("fees_24h")) < number(config.get("min_pool_fees_24h_usd")):
        return "low_pool_fees"
    projection = pool_projection(pool)
    if projection is None or projection[0] < number(config.get("min_projected_fee_tvl_pct_day")):
        return "low_projected_fee_tvl"
    return None


def stage3_pools(tokens, config, limits, page_fetcher=None, stats=None):
    page_fetcher = page_fetcher or default_pool_fetcher
    stats = stats or PoolScanStats()
    tokens_by_mint = {token_id(token): token for token in tokens}
    candidate_mints = set(tokens_by_mint)
    allowed_quote_mints = quote_mints(limits)
    best, rejects, seen_reject = {}, [], set()
    for page in range(1, METEORA_MAX_PAGES + 1):
        rows, more = page_rows_and_more(page_fetcher(page), page)
        kept = []
        for pool in rows:
            if not isinstance(pool, dict):
                continue
            mint = pool_token_mint(pool, candidate_mints, allowed_quote_mints)
            if mint is not None:
                kept.append((mint, pool))
        stats.record(len(kept))
        for mint, pool in kept:
            reason = pool_rejection_reason(pool, config)
            if reason is not None:
                key = (mint, reason)
                if key not in seen_reject:
                    reject(rejects, mint, "pool", reason)
                    seen_reject.add(key)
                continue
            candidate = build_pool_candidate(tokens_by_mint[mint], pool, config)
            if candidate is None:
                continue
            if mint not in best or candidate["projected_fee_tvl_pct_day"] > best[mint]["projected_fee_tvl_pct_day"]:
                best[mint] = candidate
        if not more:
            break
    ordered = sorted(best.values(), key=lambda row: row["projected_fee_tvl_pct_day"], reverse=True)
    return ordered[:integer(config.get("max_qualified"))], rejects, stats


def expected_fee_bounds(candidate, config):
    expected = candidate["trade_volume_24h"] * candidate["base_fee_pct"] / 100.0
    tolerance = number(config.get("fee_proportionality_tolerance"))
    return expected * (1.0 - tolerance), expected * 3.0


def route_has_pool(quote, pool):
    for item in quote.get("routePlan") or []:
        if ((item.get("swapInfo") or {}).get("ammKey")) == pool:
            return True
    return False


def parse_price_impact_bps(quote):
    if not isinstance(quote, dict) or quote.get("priceImpactPct") is None:
        return None
    try:
        return float(quote.get("priceImpactPct")) * 10000.0
    except (TypeError, ValueError):
        return None


def default_quote_fetcher(usdc, mint, amount_raw, direct):
    params = {
        "inputMint": usdc,
        "outputMint": mint,
        "amount": amount_raw,
        "slippageBps": QUOTE_SLIPPAGE_BPS,
    }
    if direct:
        params["dexes"] = "Meteora DLMM"
        params["onlyDirectRoutes"] = "true"
    return http_json(JUP_QUOTE_URL + "?" + urlencode(params, quote_via=quote))


def stage4_verify(candidates, config, limits, quote_fetcher=None):
    quote_fetcher = quote_fetcher or default_quote_fetcher
    rejects, out = [], []
    usdc = usdc_mint(limits)
    amount_raw = int(round(number(config.get("probe_size_usd")) * (10 ** USDC_DECIMALS)))
    for candidate in candidates:
        mint = candidate["mint"]
        lower, upper = expected_fee_bounds(candidate, config)
        if candidate["fees_24h"] < lower:
            reject(rejects, mint, "verify", "fees_below_expected")
            continue
        if candidate["fees_24h"] > upper:
            reject(rejects, mint, "verify", "fees_above_expected")
            continue
        unrestricted = direct = None
        try:
            unrestricted = quote_fetcher(usdc, mint, amount_raw, False)
        except Exception:
            reject(rejects, mint, "verify", "unrestricted_quote_http")
            continue
        if not route_has_pool(unrestricted or {}, candidate["pool"]):
            reject(rejects, mint, "verify", "not_in_unrestricted_route")
            continue
        try:
            direct = quote_fetcher(usdc, mint, amount_raw, True)
        except Exception:
            reject(rejects, mint, "verify", "direct_quote_http")
            continue
        impact_bps = parse_price_impact_bps(direct)
        if impact_bps is None:
            reject(rejects, mint, "verify", "missing_price_impact")
            continue
        if impact_bps > number(config.get("max_price_impact_bps_at_size")):
            reject(rejects, mint, "verify", "price_impact")
            continue
        row = dict(candidate)
        row["price_impact_bps"] = impact_bps
        out.append(row)
    return out, rejects


def compact_qualified(row):
    return {
        "acceleration": row["acceleration"],
        "mint": row["mint"],
        "pool": row["pool"],
        "price_impact_bps": row["price_impact_bps"],
        "projected_fee_tvl_pct_day": row["projected_fee_tvl_pct_day"],
        "safety_report_hash": row["safety_report_hash"],
        "symbol": row["symbol"],
        "windows_partial": row["windows_partial"],
    }


def load_open_positions(path: Path = OPEN_POSITIONS_PATH):
    rows = read_json(path, [])
    return rows if isinstance(rows, list) else []


def position_pool(position):
    return position.get("pool") or position.get("pool_address")


def held_pool_addresses(open_positions):
    return {pool for pool in (position_pool(row) for row in open_positions) if isinstance(pool, str) and pool}


def hype_pool_addresses(path: Path = POOLS_CONFIG_PATH):
    pools = read_json(path, {})
    return set(pools.get("pools") or [])


def projection_review_row(pool, config):
    projection = pool_projection(pool)
    projected = projection[0] if projection is not None else None
    return {
        "below_exit_bar": projected is None or projected < number(config.get("exit_fee_tvl_pct_day")),
        "pool": pool_address(pool),
        "projected_fee_tvl_pct_day": projected,
    }


def collect_held_pool_review(config, held_pools, hype_pools, page_fetcher=None):
    wanted = set(held_pools) - set(hype_pools)
    if not wanted:
        return []
    page_fetcher = page_fetcher or default_pool_fetcher
    found = {}
    for page in range(1, METEORA_MAX_PAGES + 1):
        rows, more = page_rows_and_more(page_fetcher(page), page)
        for pool in rows:
            if isinstance(pool, dict) and pool_address(pool) in wanted:
                found[pool_address(pool)] = projection_review_row(pool, config)
        if wanted.issubset(found) or not more:
            break
    for pool in wanted - set(found):
        found[pool] = {
            "below_exit_bar": True,
            "pool": pool,
            "projected_fee_tvl_pct_day": None,
        }
    return [found[pool] for pool in sorted(found)]


def recent_recommended_pools(path: Path, ts_ms: int):
    recent = set()
    try:
        lines = deque(path.read_text().splitlines(), maxlen=JSONL_TAIL_LIMIT)
    except FileNotFoundError:
        return recent
    for line in lines:
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("kind") == "consider_enter" and row.get("source") == "midcap_scan" and ts_ms - integer(row.get("ts_ms")) < RECOMMENDATION_TTL_MS:
            pool = row.get("pool")
            if isinstance(pool, str):
                recent.add(pool)
    return recent


def append_recommendations(path: Path, qualified, open_positions, ts_ms):
    held = held_pool_addresses(open_positions)
    recent = recent_recommended_pools(path, ts_ms)
    for row in qualified:
        if row["pool"] in held or row["pool"] in recent:
            continue
        append_jsonl(path, {
            "expires_at_ms": ts_ms + RECOMMENDATION_TTL_MS,
            "kind": "consider_enter",
            "mint": row["mint"],
            "pool": row["pool"],
            "projected_fee_tvl_pct_day": row["projected_fee_tvl_pct_day"],
            "source": "midcap_scan",
            "ts_ms": ts_ms,
        })
        recent.add(row["pool"])


def build_watchlist(ts_ms, funnel, qualified, held_pool_review, funnel_notes=None):
    doc = {
        "funnel": funnel,
        "generated_at_ms": ts_ms,
        "held_pool_review": held_pool_review,
        "note": NOTE,
        "qualified": qualified,
    }
    if funnel_notes:
        doc["funnel_notes"] = sorted(set(funnel_notes))
    return doc


def stage5_outputs(ts_ms, funnel, qualified, rejects, config, open_positions=None, held_pool_review=None, watchlist_path=WATCHLIST_PATH, archive_path=SCAN_ARCHIVE_PATH, recommendations_path=RECOMMENDATIONS_PATH, funnel_notes=None):
    open_positions = open_positions if open_positions is not None else load_open_positions()
    held_pool_review = held_pool_review if held_pool_review is not None else []
    write_json(watchlist_path, build_watchlist(ts_ms, funnel, qualified, held_pool_review, funnel_notes))
    append_jsonl(archive_path, {
        "funnel": funnel,
        "qualified": [compact_qualified(row) for row in qualified],
        "rejects_sample": rejects[:REJECT_SAMPLE_LIMIT],
        "ts_ms": ts_ms,
    })
    append_recommendations(recommendations_path, qualified, open_positions, ts_ms)


def scan_once(ts_ms=None, http=http_json, evaluator=None, pool_fetcher=None, quote_fetcher=None):
    started = time.monotonic()
    ts_ms = ts_ms if ts_ms is not None else now_ms()
    config = load_config()
    limits = load_trading_limits()
    rejects, notes = [], []
    timings = {}

    t0 = time.monotonic()
    intake, r = stage0_intake(fetch_intake_tokens(http), limits, ts_ms)
    rejects.extend(r)
    timings["intake_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    flow, r = stage1_flow(intake, config)
    rejects.extend(r)
    timings["flow_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    safe, r, n = stage2_safety(flow, evaluator=evaluator, http=http, ts_ms=ts_ms, config=config)
    rejects.extend(r)
    notes.extend(n)
    timings["safety_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    pool_candidates, r, pool_stats = stage3_pools(safe, config, limits, page_fetcher=pool_fetcher)
    rejects.extend(r)
    timings["pool_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    verified, r = stage4_verify(pool_candidates, config, limits, quote_fetcher=quote_fetcher)
    rejects.extend(r)
    timings["verify_ms"] = int((time.monotonic() - t0) * 1000)

    open_positions = load_open_positions()
    held_review = collect_held_pool_review(config, held_pool_addresses(open_positions), hype_pool_addresses(), page_fetcher=pool_fetcher)
    funnel = {
        "flow": len(flow),
        "intake": len(intake),
        "pool": len(pool_candidates),
        "qualified": len(verified),
        "safety": len(safe),
        "verify": len(verified),
    }
    stage5_outputs(ts_ms, funnel, verified, rejects, config, open_positions=open_positions, held_pool_review=held_review, funnel_notes=notes)
    timings["total_ms"] = int((time.monotonic() - started) * 1000)
    return {
        "funnel": funnel,
        "funnel_notes": notes,
        "ok": True,
        "pool_pages": pool_stats.pages,
        "qualified_count": len(verified),
        "timings": timings,
    }


def main() -> int:
    try:
        result = scan_once()
        result["peak_rss_kb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    except Exception as exc:
        print(json.dumps({
            "error": type(exc).__name__,
            "ok": False,
            "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "reason": str(exc)[:STDOUT_ERROR_LIMIT],
        }, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
