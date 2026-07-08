#!/usr/bin/env python3
"""Deterministic token-safety gate for non-whitelisted mints (fail-closed)."""
from __future__ import annotations

import hashlib
import math
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JUPITER_SEARCH = "https://lite-api.jup.ag/tokens/v2/search?query="
RUGCHECK_SUMMARY = "https://api.rugcheck.xyz/v1/tokens/{mint}/report/summary"
# Token-2022 extension scams (confiscatory transfer fee, permanent delegate) are
# rejected wholesale via the token program id (verified live: rugcheck summary
# tokenProgram field). Legit Token-2022 mid-caps are rare enough to exclude.
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
FAIL_CACHE_MS = 3_600_000

DECISIVE_RISK_NAMES = [
    "Mint Authority still enabled",
    "Freeze Authority still enabled",
]

DEFAULT_CONFIG = {
    "min_mcap_usd": 10_000_000,
    "min_holder_count": 500,
    # Jupiter's audit.topHoldersPercentage INCLUDES AMM pools and CEX wallets, so
    # established tokens routinely show 40-85% (live: ANSEM 63%, CARDS 82%). This bar is
    # a single-entity-control sanity ceiling, not the LP-Army "10-35%" doctrine number
    # (which refers to pool-excluded holder metrics). User-owned override in trading_limits.
    "max_top_holders_pct": 90,
    "min_age_hours": 48,
    "cache_hours": 6,
    "decisive_risk_names": DECISIVE_RISK_NAMES,
}


def http_json(url, timeout=12, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "meteora-agent/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n")
    os.replace(tmp, path)


def load_config(config=None):
    merged = dict(DEFAULT_CONFIG)
    limits_path = ROOT / "config" / "trading_limits.json"
    if limits_path.is_file():
        try:
            policy = json.loads(limits_path.read_text())
            section = policy.get("token_safety")
            if isinstance(section, dict):
                merged.update(section)
        except Exception:
            pass
    if isinstance(config, dict):
        merged.update({k: v for k, v in config.items() if k != "force"})
    return merged


def _finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def parse_iso_ms(value):
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return int(parsed.timestamp() * 1000)
    except Exception:
        return None


def report_hash(report):
    digest = hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
    return digest[:16]


def _decisive_risk_names(cfg):
    names = cfg.get("decisive_risk_names")
    if isinstance(names, list) and names:
        return frozenset(names)
    return frozenset(DECISIVE_RISK_NAMES)


def _rugcheck_reason_slug(name):
    slug = re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")
    return f"rugcheck_{slug}"


def _verdict(mint, passed, reasons, checked_at_ms, report):
    return {
        "mint": mint,
        "passed": passed,
        "reasons": reasons,
        "checked_at_ms": checked_at_ms,
        "report": report,
        "report_hash": report_hash(report),
    }


def _cache_path() -> Path:
    return ROOT / "state" / "token_safety_cache.json"


def _load_cache():
    if not _cache_path().is_file():
        return {}
    try:
        data = json.loads(_cache_path().read_text())
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _cache_get(mint, now_ms, force):
    if force:
        return None
    entry = _load_cache().get(mint)
    if not isinstance(entry, dict):
        return None
    expires_ms = entry.get("expires_ms")
    if not isinstance(expires_ms, (int, float)) or now_ms >= int(expires_ms):
        return None
    keys = ("mint", "passed", "reasons", "checked_at_ms", "report", "report_hash")
    if any(k not in entry for k in keys) or not isinstance(entry["passed"], bool):
        return None
    return {k: entry[k] for k in keys}


def _cache_put(verdict, cfg):
    # Verdict semantics are name-based (decisive rugcheck risks only). Old cached
    # blanket-danger failures expire within FAIL_CACHE_MS (1h TTL); no migration.
    cache = _load_cache()
    ttl_ms = int(cfg["cache_hours"] * 3_600_000) if verdict["passed"] else FAIL_CACHE_MS
    cache[verdict["mint"]] = {**verdict, "expires_ms": verdict["checked_at_ms"] + ttl_ms}
    write_json(_cache_path(), cache)


def _fetch_jupiter(mint, http):
    url = JUPITER_SEARCH + urllib.parse.quote(mint)
    try:
        rows = http(url)
    except Exception as exc:
        raise RuntimeError("token_stats_unreachable") from exc
    if not isinstance(rows, list):
        raise RuntimeError("token_stats_unreachable")
    record = next((row for row in rows if row.get("id") == mint), None)
    if record is None:
        raise RuntimeError("token_not_found")
    return record


def _fetch_rugcheck(mint, http):
    url = RUGCHECK_SUMMARY.format(mint=mint)
    try:
        return http(url)
    except Exception as exc:
        raise RuntimeError("rugcheck_unreachable") from exc


def _compact_report(jupiter, rugcheck):
    audit = jupiter.get("audit") if isinstance(jupiter.get("audit"), dict) else {}
    first_pool = jupiter.get("firstPool") if isinstance(jupiter.get("firstPool"), dict) else {}
    risks = rugcheck.get("risks") if isinstance(rugcheck.get("risks"), list) else []
    return {
        "firstPool": {"createdAt": first_pool.get("createdAt")},
        "mcap": jupiter.get("mcap"),
        "holderCount": jupiter.get("holderCount"),
        "isVerified": jupiter.get("isVerified"),
        "organicScore": jupiter.get("organicScore"),
        "organicScoreLabel": jupiter.get("organicScoreLabel"),
        "audit": {
            "mintAuthorityDisabled": audit.get("mintAuthorityDisabled"),
            "freezeAuthorityDisabled": audit.get("freezeAuthorityDisabled"),
            "topHoldersPercentage": audit.get("topHoldersPercentage"),
        },
        "rugcheck": {
            "score_normalised": rugcheck.get("score_normalised"),
            "tokenProgram": rugcheck.get("tokenProgram"),
            "risks": [{"name": risk.get("name"), "level": risk.get("level")} for risk in risks if isinstance(risk, dict)],
        },
    }


def _evaluate_checks(jupiter, rugcheck, cfg, now_ms):
    reasons = []
    audit = jupiter.get("audit") if isinstance(jupiter.get("audit"), dict) else None
    if not isinstance(audit, dict):
        reasons.append("mint_authority_unknown")
        reasons.append("freeze_authority_unknown")
        reasons.append("top_holders_pct_unknown")
    else:
        mint_disabled = audit.get("mintAuthorityDisabled")
        if not isinstance(mint_disabled, bool):
            reasons.append("mint_authority_unknown")
        elif not mint_disabled:
            reasons.append("mint_authority_enabled")
        freeze_disabled = audit.get("freezeAuthorityDisabled")
        if not isinstance(freeze_disabled, bool):
            reasons.append("freeze_authority_unknown")
        elif not freeze_disabled:
            reasons.append("freeze_authority_enabled")
        top_holders = audit.get("topHoldersPercentage")
        if not _finite_number(top_holders):
            reasons.append("top_holders_pct_unknown")
        elif float(top_holders) > float(cfg["max_top_holders_pct"]):
            reasons.append("top_holders_pct_exceeded")

    first_pool = jupiter.get("firstPool") if isinstance(jupiter.get("firstPool"), dict) else {}
    created_ms = parse_iso_ms(first_pool.get("createdAt"))
    min_age_ms = int(float(cfg["min_age_hours"]) * 3_600_000)
    if created_ms is None:
        reasons.append("token_age_unknown")
    elif now_ms - created_ms < min_age_ms:
        reasons.append("token_too_young")

    mcap = jupiter.get("mcap")
    if not _finite_number(mcap):
        reasons.append("mcap_unknown")
    elif float(mcap) < float(cfg["min_mcap_usd"]):
        reasons.append("mcap_below_minimum")

    holder_count = jupiter.get("holderCount")
    if not _finite_number(holder_count):
        reasons.append("holder_count_unknown")
    elif int(holder_count) < int(cfg["min_holder_count"]):
        reasons.append("holder_count_below_minimum")

    organic_label = jupiter.get("organicScoreLabel")
    if organic_label not in ("medium", "high"):
        reasons.append("organic_score_label_invalid")

    score_normalised = rugcheck.get("score_normalised")
    if score_normalised is None:
        reasons.append("rugcheck_score_missing")
    if rugcheck.get("tokenProgram") == TOKEN_2022_PROGRAM:
        reasons.append("token_2022_program")
    decisive = _decisive_risk_names(cfg)
    for risk in rugcheck.get("risks") or []:
        if not isinstance(risk, dict):
            continue
        name = risk.get("name")
        level = risk.get("level")
        if name in decisive and level in ("danger", "high"):
            reasons.append(_rugcheck_reason_slug(name))

    return reasons


def _evaluate_token_impl(mint, *, http=None, now_ms=None, config=None):
    cfg = load_config(config)
    force = bool(isinstance(config, dict) and config.get("force"))
    now_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    cached = _cache_get(mint, now_ms, force)
    if cached is not None:
        return cached

    fetch = http or http_json
    jupiter = _fetch_jupiter(mint, fetch)
    rugcheck = _fetch_rugcheck(mint, fetch)
    report = _compact_report(jupiter, rugcheck)
    reasons = _evaluate_checks(jupiter, rugcheck, cfg, now_ms)
    verdict = _verdict(mint, not reasons, reasons, now_ms, report)
    _cache_put(verdict, cfg)
    return verdict


def evaluate_token(mint, *, http=None, now_ms=None, config=None):
    try:
        return _evaluate_token_impl(mint, http=http, now_ms=now_ms, config=config)
    except Exception as exc:
        checked_at_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
        reason = str(exc) if str(exc) in {
            "token_stats_unreachable",
            "token_not_found",
            "rugcheck_unreachable",
        } else f"gate_error:{type(exc).__name__}"
        verdict = _verdict(mint, False, [reason], checked_at_ms, {})
        try:
            _cache_put(verdict, load_config(config))
        except Exception:
            pass
        return verdict


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print("usage: token_safety.py <mint> [--force]", file=sys.stderr)
        return 1
    mint = args[0]
    force = "--force" in args[1:]
    verdict = evaluate_token(mint, config={"force": force} if force else None)
    print(json.dumps(verdict, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
