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
DEXSCREENER_TOKEN_URL = "https://api.dexscreener.com/latest/dex/tokens/"
METEORA_POOL_URL = "https://dlmm.datapi.meteora.ag/pools/"
JUP_QUOTE_URL = "https://lite-api.jup.ag/swap/v1/quote"
USER_AGENT = "meteora-agent/1.0"

# Scanner-owned intake defaults. Stage2 still lets token_safety load user-owned
# trading_limits by passing config=None.
DEFAULT_MIN_AGE_HOURS = 24
DEFAULT_MIN_MCAP_USD = 5_000_000
DEFAULT_EXCLUDED_TAGS = frozenset({"lst", "original-lst", "stable", "stablecoin"})
DEFAULT_NARRATIVE_MAX_AGE_DAYS = 7
USDC_DECIMALS = 6
DEXSCREENER_MAX_POOLS_PER_TOKEN = 6
QUOTE_SLIPPAGE_BPS = 50
RECOMMENDATION_TTL_MS = 6 * 60 * 60 * 1000
JSONL_TAIL_LIMIT = 500
STDOUT_ERROR_LIMIT = 240
NOTE = "Research output. Entries flow through executor gates + token_safety at execution."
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


def _spread_sample(rejects, per_stage=5):
    seen, out = {}, []
    for row in rejects:
        stage = row.get("stage")
        if seen.get(stage, 0) < per_stage:
            out.append(row)
            seen[stage] = seen.get(stage, 0) + 1
    return out


def reject(rejects, mint, stage, reason):
    rejects.append({"mint": mint, "stage": stage, "reason": reason})


def load_config(path: Path = CONFIG_PATH):
    return read_json(path, {})


def load_trading_limits(path: Path = TRADING_LIMITS_PATH):
    return read_json(path, {})


def universe_mints(limits):
    universe = limits.get("universe") or {}
    allowed = universe.get("allowed_mints") or {}
    gas = universe.get("gas_reserve_mint") or {}
    mints = {mint for mint in allowed.values() if isinstance(mint, str) and mint}
    mints.update(mint for mint in gas.values() if isinstance(mint, str) and mint)
    return mints


def configured_mints(config, key):
    values = config.get(key) or []
    return [mint for mint in values if isinstance(mint, str) and mint]


DEFAULT_DISCOVERY_QUOTE_MINTS = ("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "So11111111111111111111111111111111111111112")
DEFAULT_EXECUTABLE_QUOTE_MINTS = ("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",)


def quote_mints(config):
    mints = set(configured_mints(config, "discovery_quote_mints"))
    return mints or set(DEFAULT_DISCOVERY_QUOTE_MINTS)


def executable_quote_mints(config):
    mints = set(configured_mints(config, "executable_quote_mints"))
    return mints or set(DEFAULT_EXECUTABLE_QUOTE_MINTS)


def usdc_mint(config, limits):
    executable = configured_mints(config, "executable_quote_mints")
    if executable:
        return executable[0]
    return ((limits.get("universe") or {}).get("allowed_mints") or {}).get("USDC")


def scanner_intake_bars(config):
    config = config or {}
    return {
        "min_age_hours": number(config.get("min_age_hours"), DEFAULT_MIN_AGE_HOURS),
        "min_mcap_usd": number(config.get("min_mcap_usd"), DEFAULT_MIN_MCAP_USD),
    }


# Hardcoded backstops for the class bars: config/midcap_scan.json is
# reflection-editable, so a mangled `classes` section must degrade to these,
# never to zero-valued bars.
DEFAULT_CLASS_BARS = {
    "narrative": {
        "min_mcap_usd": 5_000_000,
        "min_raw_volume_24h_usd": 10_000_000,
        "min_projected_fee_tvl_pct_day": 3.0,
        "net_pnl_stop_pct": -8,
        "recommended_max_position_usd": 100,
    },
    "runner": {
        "min_mcap_usd": 10_000_000,
        "min_raw_volume_24h_usd": 3_000_000,
        "min_projected_fee_tvl_pct_day": 1.5,
        "net_pnl_stop_pct": -10,
        "recommended_max_position_usd": 200,
    },
}


def token_classes(config):
    classes = (config or {}).get("classes")
    return classes if isinstance(classes, dict) else {}


def token_class_config(config, token_class):
    row = token_classes(config).get(token_class)
    return row if isinstance(row, dict) else {}


def class_bar(config, token_class, key):
    # Unknown class falls back to the stricter runner backstop, never to zero.
    backstop = (DEFAULT_CLASS_BARS.get(token_class) or DEFAULT_CLASS_BARS["runner"]).get(key)
    return number(token_class_config(config, token_class).get(key), backstop)


def token_age_ms(token, ts_ms):
    created_at = parse_created_at_ms((token.get("firstPool") or {}).get("createdAt"))
    if created_at is None:
        return None
    return ts_ms - created_at


def token_class_for_age(age_ms, config):
    narrative = token_class_config(config, "narrative")
    max_age_days = number(narrative.get("max_age_days"), DEFAULT_NARRATIVE_MAX_AGE_DAYS)
    return "narrative" if age_ms < max_age_days * 24 * 60 * 60 * 1000 else "runner"


def token_stop_pct(config, token_class):
    configured = token_class_config(config, token_class).get("net_pnl_stop_pct")
    if configured is not None:
        return number(configured, -10)
    fallback = (config or {}).get("default_net_pnl_stop_pct")
    if fallback is not None:
        return number(fallback, -10)
    return class_bar(config, token_class, "net_pnl_stop_pct") or -10


def token_max_position_usd(config, token_class):
    value = token_class_config(config, token_class).get("recommended_max_position_usd")
    return number(value, None)


def excluded_tags(config):
    tags = (config or {}).get("excluded_tags")
    if isinstance(tags, list) and tags:
        return frozenset(str(tag) for tag in tags)
    return DEFAULT_EXCLUDED_TAGS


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


def stage0_intake(tokens, limits, ts_ms=None, config=None):
    ts_ms = ts_ms if ts_ms is not None else now_ms()
    seen, out, rejects = set(), [], []
    core_mints = universe_mints(limits)
    bars = scanner_intake_bars(config)
    drop_tags = excluded_tags(config)
    for token in tokens or []:
        mint = token_id(token)
        if not isinstance(mint, str) or not mint or mint in seen:
            continue
        seen.add(mint)
        if mint in core_mints:
            reject(rejects, mint, "intake", "core_mint")
            continue
        tags = token.get("tags")
        if isinstance(tags, list) and drop_tags.intersection(tags):
            reject(rejects, mint, "intake", "excluded_token_class")
            continue
        age_ms = token_age_ms(token, ts_ms)
        if age_ms is None or age_ms < bars["min_age_hours"] * 60 * 60 * 1000:
            reject(rejects, mint, "intake", "too_young")
            continue
        if token_mcap(token) < bars["min_mcap_usd"]:
            reject(rejects, mint, "intake", "low_mcap")
            continue
        token["token_class"] = token_class_for_age(age_ms, config)
        out.append(token)
    return out, rejects


def stage1_flow(tokens, config):
    out, rejects = [], []
    min_traders = number(config.get("min_traders_24h"))
    max_pump = number(config.get("max_price_pump_24h_pct"))
    ratio_lo, ratio_hi = [number(v) for v in config.get("buy_sell_ratio_band", [0, 0])]
    for token in tokens:
        mint = token_id(token)
        token_class = token.get("token_class")
        stats = token.get("stats24h") or {}
        buy = number(stats.get("buyVolume")) or number(stats.get("buyOrganicVolume"))
        sell = number(stats.get("sellVolume")) or number(stats.get("sellOrganicVolume"))
        label = token.get("organicScoreLabel")  # top-level field on the token, NOT in stats24h
        traders = number(stats.get("numTraders"))
        price_change = number(stats.get("priceChange"))
        token["organic_score_label"] = label
        passed = True
        if token_mcap(token) < class_bar(config, token_class, "min_mcap_usd"):
            reject(rejects, mint, "flow", "mcap_below_class_minimum")
            passed = False
        if buy + sell < class_bar(config, token_class, "min_raw_volume_24h_usd"):
            reject(rejects, mint, "flow", "low_raw_volume")
            passed = False
        if sell == 0 or not (ratio_lo <= buy / sell <= ratio_hi):
            reject(rejects, mint, "flow", "buy_sell_ratio")
            passed = False
        if traders < min_traders:
            reject(rejects, mint, "flow", "low_traders")
            passed = False
        if "priceChange" not in stats or stats.get("priceChange") is None:
            reject(rejects, mint, "flow", "missing_price_change")
            passed = False
        if price_change > max_pump:
            reject(rejects, mint, "flow", "price_pumped")
            passed = False
        if passed:
            out.append(token)
    return out, rejects


def import_token_evaluator():
    try:
        from scripts.token_safety import evaluate_token
    except ImportError:
        try:
            from token_safety import evaluate_token  # direct-script execution path
        except Exception:
            return None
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
        self.tokens = 0
        self.pools = 0

    def record(self, kept_count):
        self.tokens += 1
        self.pages = self.tokens
        self.max_intermediate_len = max(self.max_intermediate_len, kept_count)
        self.pools += kept_count


def dexscreener_token_url(mint):
    return DEXSCREENER_TOKEN_URL + quote(mint, safe="")


def meteora_pool_url(address):
    return METEORA_POOL_URL + quote(address, safe="")


def default_token_pools_fetcher(mint):
    return http_json(dexscreener_token_url(mint))


def default_pool_fetcher(address):
    return http_json(meteora_pool_url(address))


def pool_address(pool):
    return pool.get("address") or pool.get("pool_address") or pool.get("pairAddress")


def pool_hidden(pool):
    return bool(pool.get("is_blacklisted"))


def token_address(pool, side):
    token = pool.get(side) or {}
    return token.get("address") if isinstance(token, dict) else None


def dexscreener_pool_address(row):
    addr = row.get("pairAddress")
    return addr if isinstance(addr, str) and addr else None


def dexscreener_volume_h24(row):
    return number((row.get("volume") or {}).get("h24"))


def dexscreener_dlmm_quote_pool(row, mint, allowed_quote_mints):
    if row.get("chainId") != "solana" or row.get("dexId") != "meteora":
        return False
    if "DLMM" not in (row.get("labels") or []):
        return False
    base = (row.get("baseToken") or {}).get("address")
    quote_mint = (row.get("quoteToken") or {}).get("address")
    return base == mint and quote_mint in allowed_quote_mints and dexscreener_pool_address(row) is not None


def dexscreener_pairs(data):
    if not isinstance(data, dict):
        return []
    pairs = data.get("pairs") or []
    return pairs if isinstance(pairs, list) else []


def discover_token_pool_refs(data, mint, allowed_quote_mints):
    rows = [row for row in dexscreener_pairs(data) if isinstance(row, dict) and dexscreener_dlmm_quote_pool(row, mint, allowed_quote_mints)]
    rows.sort(key=dexscreener_volume_h24, reverse=True)
    return [
        {
            "pool": dexscreener_pool_address(row),
            "quote_mint": (row.get("quoteToken") or {}).get("address"),
        }
        for row in rows[:DEXSCREENER_MAX_POOLS_PER_TOKEN]
    ]


def extract_pool_fee_windows(pool):
    fees_obj = pool.get("fees") if isinstance(pool.get("fees"), dict) else {}
    values, projections = {}, {}
    liquidity = number(pool.get("tvl"))
    for name, hours in WINDOW_HOURS.items():
        value = fees_obj.get(name)
        if value is None:
            continue
        fee_value = number(value, None)
        if fee_value is None or liquidity <= 0:
            continue
        values[name] = fee_value
        projections[name] = fee_value / liquidity * (24.0 / hours) * 100.0
    windows_partial = len(values) != len(WINDOW_HOURS)
    return values, projections, windows_partial


def pool_projection(pool):
    _values, projections, windows_partial = extract_pool_fee_windows(pool)
    if not projections:
        return None
    projected = min(projections.values())
    acceleration = projections.get("1h") is not None and projections.get("24h") is not None and projections["1h"] >= projections["24h"]
    return projected, acceleration, windows_partial


def build_pool_candidate(token, pool, config, quote_mint):
    projection = pool_projection(pool)
    if projection is None:
        return None
    projected, acceleration, windows_partial = projection
    mint = token_id(token)
    pool_config = pool.get("pool_config") or {}
    fees = pool.get("fees") or {}
    volume = pool.get("volume") or {}
    return {
        "mint": mint,
        "symbol": token_symbol(token),
        "mcap": token_mcap(token),
        "token_class": token.get("token_class"),
        "net_pnl_stop_pct": token_stop_pct(config, token.get("token_class")),
        "recommended_max_position_usd": token_max_position_usd(config, token.get("token_class")),
        "organic_score_label": token.get("organic_score_label", token.get("organicScoreLabel")),
        "pool": pool_address(pool),
        "bin_step": integer(pool_config.get("bin_step")),
        "base_fee_pct": number(pool_config.get("base_fee_pct")),
        "tvl_usd": number(pool.get("tvl")),
        "fees_24h": number(fees.get("24h")),
        "trade_volume_24h": number(volume.get("24h")),
        "projected_fee_tvl_pct_day": projected,
        "quote_mint": quote_mint,
        "acceleration": acceleration,
        "price_impact_bps": None,
        "safety_report_hash": (token.get("safety") or {}).get("report_hash"),
        "windows_partial": windows_partial,
    }


def pool_rejection_reason(pool, config, token_class=None):
    tvl_lo, tvl_hi = [number(v) for v in config.get("pool_tvl_band_usd", [0, 0])]
    bin_lo, bin_hi = [number(v) for v in config.get("bin_step_band", [0, 0])]
    fee_lo, fee_hi = [number(v) for v in config.get("base_fee_band_pct", [0, 0])]
    pool_config = pool.get("pool_config") or {}
    fees = pool.get("fees") or {}
    if pool_hidden(pool):
        return "hidden_or_blacklisted"
    if not (tvl_lo <= number(pool.get("tvl")) <= tvl_hi):
        return "pool_tvl"
    if not (bin_lo <= integer(pool_config.get("bin_step")) <= bin_hi):
        return "bin_step"
    if not (fee_lo <= number(pool_config.get("base_fee_pct")) <= fee_hi):
        return "base_fee"
    if number(fees.get("24h")) < number(config.get("min_pool_fees_24h_usd")):
        return "low_pool_fees"
    projection = pool_projection(pool)
    projection_bar = class_bar(config, token_class, "min_projected_fee_tvl_pct_day")
    if projection_bar is None:
        projection_bar = number(config.get("min_projected_fee_tvl_pct_day"), 1.5)
    if projection is None or projection[0] < projection_bar:
        return "low_projected_fee_tvl"
    return None


def stage3_pools(tokens, config, limits, token_pools_fetcher=None, pool_fetcher=None, stats=None):
    token_pools_fetcher = token_pools_fetcher or default_token_pools_fetcher
    pool_fetcher = pool_fetcher or default_pool_fetcher
    stats = stats or PoolScanStats()
    allowed_quote_mints = quote_mints(config)
    best, rejects, seen_reject = {}, [], set()
    for token in tokens:
        mint = token_id(token)
        try:
            pool_refs = discover_token_pool_refs(token_pools_fetcher(mint), mint, allowed_quote_mints)
        except Exception:
            reject(rejects, mint, "pool", "token_pools_http")
            stats.record(0)
            continue
        stats.record(len(pool_refs))
        for ref in pool_refs:
            address = ref.get("pool")
            quote_mint = ref.get("quote_mint")
            try:
                pool = pool_fetcher(address)
            except Exception:
                reject(rejects, mint, "pool", "pool_http")
                continue
            if not isinstance(pool, dict):
                reject(rejects, mint, "pool", "pool_http")
                continue
            if token_address(pool, "token_x") != mint:
                reject(rejects, mint, "pool", "candidate_not_token_x")
                continue
            if token_address(pool, "token_y") != quote_mint:
                reject(rejects, mint, "pool", "candidate_not_quote_token_y")
                continue
            reason = pool_rejection_reason(pool, config, token.get("token_class"))
            if reason is not None:
                key = (mint, reason)
                if key not in seen_reject:
                    reject(rejects, mint, "pool", reason)
                    seen_reject.add(key)
                continue
            candidate = build_pool_candidate(token, pool, config, quote_mint)
            if candidate is None:
                continue
            key = (mint, quote_mint)
            if key not in best or candidate["projected_fee_tvl_pct_day"] > best[key]["projected_fee_tvl_pct_day"]:
                best[key] = candidate
    ordered = sorted(best.values(), key=lambda row: row["projected_fee_tvl_pct_day"], reverse=True)
    return ordered[:integer(config.get("max_qualified"))], rejects, stats


def expected_fee_bounds(candidate, config):
    expected = candidate["trade_volume_24h"] * candidate["base_fee_pct"] / 100.0
    tolerance = number(config.get("fee_proportionality_tolerance"))
    upper_multiple = number(config.get("fee_proportionality_upper_multiple"), 3.0)
    return expected * (1.0 - tolerance), expected * upper_multiple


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
    usdc = usdc_mint(config, limits)
    executable_mints = executable_quote_mints(config)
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
        # Routability is a TOKEN property (honeypot/blacklist protection): the
        # unrestricted quote must produce a route at all. Whether OUR candidate
        # pool is in Jupiter's route plan is informational — the router prefers
        # the deepest pool while we deliberately pick the highest-fee/TVL one,
        # so multi-pool tokens (the biggest earners) routinely route elsewhere.
        # Wash pools are caught by the fee-proportionality bounds above.
        if not (unrestricted or {}).get("routePlan"):
            reject(rejects, mint, "verify", "token_not_routable")
            continue
        candidate["pool_in_route"] = route_has_pool(unrestricted or {}, candidate["pool"])
        quote_mint = candidate.get("quote_mint")
        if quote_mint is not None and quote_mint not in executable_mints:
            row = dict(candidate)
            row["price_impact_bps"] = None
            row["depth_unverified"] = True
            out.append(row)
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
    out = {
        "acceleration": row["acceleration"],
        "mint": row["mint"],
        "net_pnl_stop_pct": row.get("net_pnl_stop_pct"),
        "organic_score_label": row.get("organic_score_label"),
        "pool": row["pool"],
        "price_impact_bps": row["price_impact_bps"],
        "projected_fee_tvl_pct_day": row["projected_fee_tvl_pct_day"],
        "quote_mint": row["quote_mint"],
        "recommended_max_position_usd": row.get("recommended_max_position_usd"),
        "safety_report_hash": row["safety_report_hash"],
        "symbol": row["symbol"],
        "token_class": row.get("token_class"),
        "windows_partial": row["windows_partial"],
    }
    if "depth_unverified" in row:
        out["depth_unverified"] = row["depth_unverified"]
    return out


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
        # An unmeasurable projection must never assert "below bar" (that could push
        # the trader/enforcer toward closing a healthy position on missing data).
        "below_exit_bar": None if projected is None else projected < number(config.get("exit_fee_tvl_pct_day")),
        "pool": pool_address(pool),
        "projected_fee_tvl_pct_day": projected,
    }


def collect_held_pool_review(config, held_pools, hype_pools, pool_fetcher=None):
    wanted = set(held_pools) - set(hype_pools)
    if not wanted:
        return []
    pool_fetcher = pool_fetcher or default_pool_fetcher
    found = {}
    for pool in wanted:
        try:
            row = pool_fetcher(pool)
            found[pool] = projection_review_row(row, config) if isinstance(row, dict) else {
                "below_exit_bar": None,
                "pool": pool,
                "projected_fee_tvl_pct_day": None,
            }
        except Exception:
            found[pool] = {
                "below_exit_bar": None,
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


def append_recommendations(path: Path, qualified, open_positions, ts_ms, executable_mints):
    held = held_pool_addresses(open_positions)
    recent = recent_recommended_pools(path, ts_ms)
    for row in qualified:
        if row.get("quote_mint") not in executable_mints:
            continue
        if row["pool"] in held or row["pool"] in recent:
            continue
        append_jsonl(path, {
            "expires_at_ms": ts_ms + RECOMMENDATION_TTL_MS,
            "kind": "consider_enter",
            "mint": row["mint"],
            "net_pnl_stop_pct": row.get("net_pnl_stop_pct"),
            "organic_score_label": row.get("organic_score_label"),
            "pool": row["pool"],
            "projected_fee_tvl_pct_day": row["projected_fee_tvl_pct_day"],
            "quote_mint": row["quote_mint"],
            "recommended_action": "consider_enter",
            "recommended_max_position_usd": row.get("recommended_max_position_usd"),
            "source": "midcap_scan",
            "status": "active",
            "token_class": row.get("token_class"),
            "ts_ms": ts_ms,
        })
        recent.add(row["pool"])


def build_watchlist(ts_ms, funnel, qualified, held_pool_review, funnel_notes=None):
    doc = {
        "funnel": funnel,
        "generated_at_ms": ts_ms,
        "held_pool_review": held_pool_review,
        "note": NOTE,
        "qualified": [watchlist_qualified_row(row) for row in qualified],
    }
    if funnel_notes:
        doc["funnel_notes"] = sorted(set(funnel_notes))
    return doc


def watchlist_qualified_row(row):
    out = dict(row)
    out.pop("trade_volume_24h", None)
    return out


def stage5_outputs(ts_ms, funnel, qualified, rejects, config, open_positions=None, held_pool_review=None, watchlist_path=WATCHLIST_PATH, archive_path=SCAN_ARCHIVE_PATH, recommendations_path=RECOMMENDATIONS_PATH, funnel_notes=None):
    open_positions = open_positions if open_positions is not None else load_open_positions()
    held_pool_review = held_pool_review if held_pool_review is not None else []
    write_json(watchlist_path, build_watchlist(ts_ms, funnel, qualified, held_pool_review, funnel_notes))
    append_jsonl(archive_path, {
        "funnel": funnel,
        "qualified": [compact_qualified(row) for row in qualified],
        "rejects_sample": _spread_sample(rejects),
        "ts_ms": ts_ms,
    })
    append_recommendations(recommendations_path, qualified, open_positions, ts_ms, executable_quote_mints(config))


def scan_once(ts_ms=None, http=http_json, evaluator=None, token_pools_fetcher=None, pool_fetcher=None, quote_fetcher=None):
    started = time.monotonic()
    ts_ms = ts_ms if ts_ms is not None else now_ms()
    config = load_config()
    limits = load_trading_limits()
    rejects, notes = [], []
    timings = {}

    t0 = time.monotonic()
    intake, r = stage0_intake(fetch_intake_tokens(http), limits, ts_ms, config=config)
    rejects.extend(r)
    timings["intake_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    flow, r = stage1_flow(intake, config)
    rejects.extend(r)
    timings["flow_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    safe, r, n = stage2_safety(flow, evaluator=evaluator, http=http, ts_ms=ts_ms, config=None)
    rejects.extend(r)
    notes.extend(n)
    timings["safety_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    pool_candidates, r, pool_stats = stage3_pools(safe, config, limits, token_pools_fetcher=token_pools_fetcher, pool_fetcher=pool_fetcher)
    rejects.extend(r)
    timings["pool_ms"] = int((time.monotonic() - t0) * 1000)

    t0 = time.monotonic()
    verified, r = stage4_verify(pool_candidates, config, limits, quote_fetcher=quote_fetcher)
    rejects.extend(r)
    timings["verify_ms"] = int((time.monotonic() - t0) * 1000)

    open_positions = load_open_positions()
    held_review = collect_held_pool_review(config, held_pool_addresses(open_positions), hype_pool_addresses(), pool_fetcher=pool_fetcher)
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
