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
TOKEN_2022_PROGRAM = "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
DEFAULT_RPC_URL = "https://api.mainnet-beta.solana.com"
DEFAULT_TOKEN_2022_EXTENSION_ALLOWLIST = ["metadataPointer", "tokenMetadata"]
FAIL_CACHE_MS = 3_600_000

DECISIVE_RISK_NAMES = [
    "Mint Authority still enabled",
    "Freeze Authority still enabled",
]

DEFAULT_CONFIG = {
    "min_mcap_usd": 5_000_000,
    "min_holder_count": 500,
    # Jupiter's audit.topHoldersPercentage INCLUDES AMM pools and CEX wallets, so
    # established tokens routinely show 40-85% (live: ANSEM 63%, CARDS 82%). This bar is
    # a single-entity-control sanity ceiling, not the LP-Army "10-35%" doctrine number
    # (which refers to pool-excluded holder metrics). User-owned override in trading_limits.
    "max_top_holders_pct": 90,
    "min_age_hours": 24,
    "cache_hours": 6,
    "decisive_risk_names": DECISIVE_RISK_NAMES,
    "rpc_url": DEFAULT_RPC_URL,
    "token_2022_extension_allowlist": DEFAULT_TOKEN_2022_EXTENSION_ALLOWLIST,
}


def http_json(url, timeout=12, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "meteora-agent/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode())


def rpc_post_json(url, payload, timeout=12, headers=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers=headers or {"User-Agent": "meteora-agent/1.0", "Content-Type": "application/json"},
        method="POST",
    )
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


def _fetch_mint_account(mint, rpc_post):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "getAccountInfo",
        "params": [mint, {"encoding": "jsonParsed"}],
    }
    try:
        response = rpc_post(payload)
    except Exception:
        return None
    if not isinstance(response, dict):
        return None
    result = response.get("result")
    if not isinstance(result, dict):
        return None
    value = result.get("value")
    return value if isinstance(value, dict) else None


def _mint_owner(mint_account):
    if not isinstance(mint_account, dict):
        return None
    owner = mint_account.get("owner")
    return owner if isinstance(owner, str) else None


def _mint_info(mint_account):
    if not isinstance(mint_account, dict):
        return None
    data = mint_account.get("data")
    if not isinstance(data, dict):
        return None
    parsed = data.get("parsed")
    if not isinstance(parsed, dict):
        return None
    info = parsed.get("info")
    return info if isinstance(info, dict) else None


def _mint_extensions(mint_account):
    info = _mint_info(mint_account)
    extensions = info.get("extensions") if isinstance(info, dict) else None
    if not isinstance(extensions, list):
        return []
    names = []
    for extension in extensions:
        name = extension.get("extension") if isinstance(extension, dict) else None
        if isinstance(name, str):
            names.append(name)
    return names


def _token_2022_allowlist(cfg):
    allowlist = cfg.get("token_2022_extension_allowlist")
    if not isinstance(allowlist, list):
        return frozenset(DEFAULT_TOKEN_2022_EXTENSION_ALLOWLIST)
    return frozenset(name for name in allowlist if isinstance(name, str))


def _onchain_authority_disabled(mint_account, field):
    info = _mint_info(mint_account)
    if not isinstance(info, dict) or field not in info:
        return None
    return info.get(field) is None


def _authority_source(jupiter, mint_account):
    audit = jupiter.get("audit") if isinstance(jupiter.get("audit"), dict) else None
    jupiter_has_both = (
        isinstance(audit, dict)
        and isinstance(audit.get("mintAuthorityDisabled"), bool)
        and isinstance(audit.get("freezeAuthorityDisabled"), bool)
    )
    if jupiter_has_both:
        return "jupiter"
    if (
        _onchain_authority_disabled(mint_account, "mintAuthority") is not None
        or _onchain_authority_disabled(mint_account, "freezeAuthority") is not None
    ):
        return "onchain"
    return None


def _compact_report(jupiter, rugcheck, mint_account=None):
    audit = jupiter.get("audit") if isinstance(jupiter.get("audit"), dict) else {}
    first_pool = jupiter.get("firstPool") if isinstance(jupiter.get("firstPool"), dict) else {}
    risks = rugcheck.get("risks") if isinstance(rugcheck.get("risks"), list) else []
    token_program = _mint_owner(mint_account) or rugcheck.get("tokenProgram")
    return {
        "firstPool": {"createdAt": first_pool.get("createdAt")},
        "mcap": jupiter.get("mcap"),
        "holderCount": jupiter.get("holderCount"),
        "isVerified": jupiter.get("isVerified"),
        "organicScore": jupiter.get("organicScore"),
        "organicScoreLabel": jupiter.get("organicScoreLabel"),
        "token_program": token_program,
        "extensions": _mint_extensions(mint_account),
        "authority_source": _authority_source(jupiter, mint_account),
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


def _evaluate_checks(jupiter, rugcheck, cfg, now_ms, mint_account=None):
    reasons = []
    audit = jupiter.get("audit") if isinstance(jupiter.get("audit"), dict) else None
    if not isinstance(audit, dict):
        reasons.append("top_holders_pct_unknown")
    else:
        top_holders = audit.get("topHoldersPercentage")
        if not _finite_number(top_holders):
            reasons.append("top_holders_pct_unknown")
        elif float(top_holders) > float(cfg["max_top_holders_pct"]):
            reasons.append("top_holders_pct_exceeded")

    mint_disabled = audit.get("mintAuthorityDisabled") if isinstance(audit, dict) else None
    if isinstance(mint_disabled, bool):
        if not mint_disabled:
            reasons.append("mint_authority_enabled")
    else:
        onchain_mint_disabled = _onchain_authority_disabled(mint_account, "mintAuthority")
        if onchain_mint_disabled is None:
            reasons.append("mint_authority_unknown")
        elif not onchain_mint_disabled:
            reasons.append("mint_authority_enabled")

    freeze_disabled = audit.get("freezeAuthorityDisabled") if isinstance(audit, dict) else None
    if isinstance(freeze_disabled, bool):
        if not freeze_disabled:
            reasons.append("freeze_authority_enabled")
    else:
        onchain_freeze_disabled = _onchain_authority_disabled(mint_account, "freezeAuthority")
        if onchain_freeze_disabled is None:
            reasons.append("freeze_authority_unknown")
        elif not onchain_freeze_disabled:
            reasons.append("freeze_authority_enabled")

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

    score_normalised = rugcheck.get("score_normalised")
    if score_normalised is None:
        reasons.append("rugcheck_score_missing")
    reported_t22 = TOKEN_2022_PROGRAM in (rugcheck.get("tokenProgram"), jupiter.get("tokenProgram"))
    owner = _mint_owner(mint_account)
    if reported_t22 and not (owner and _mint_info(mint_account) is not None):
        reasons.append("token_2022_unverifiable")
    elif owner == TOKEN_2022_PROGRAM:
        allowlist = _token_2022_allowlist(cfg)
        for extension in _mint_extensions(mint_account):
            if extension not in allowlist:
                reasons.append(f"token_2022_extension_{extension}")
    decisive = _decisive_risk_names(cfg)
    for risk in rugcheck.get("risks") or []:
        if not isinstance(risk, dict):
            continue
        name = risk.get("name")
        level = risk.get("level")
        if name in decisive and level in ("danger", "high"):
            reasons.append(_rugcheck_reason_slug(name))

    return reasons


def _needs_mint_account(jupiter, rugcheck):
    # Either source naming Token-2022 triggers the on-chain read; rugcheck and
    # Jupiter have each omitted fields the other carried.
    if TOKEN_2022_PROGRAM in (rugcheck.get("tokenProgram"), jupiter.get("tokenProgram")):
        return True
    audit = jupiter.get("audit") if isinstance(jupiter.get("audit"), dict) else None
    if not isinstance(audit, dict):
        return True
    return not (
        isinstance(audit.get("mintAuthorityDisabled"), bool)
        and isinstance(audit.get("freezeAuthorityDisabled"), bool)
    )


def _evaluate_token_impl(mint, *, http=None, rpc_post=None, now_ms=None, config=None):
    cfg = load_config(config)
    force = bool(isinstance(config, dict) and config.get("force"))
    now_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    cached = _cache_get(mint, now_ms, force)
    if cached is not None:
        return cached

    fetch = http or http_json
    jupiter = _fetch_jupiter(mint, fetch)
    rugcheck = _fetch_rugcheck(mint, fetch)
    mint_account = None
    if _needs_mint_account(jupiter, rugcheck):
        post = rpc_post or rpc_post_json
        rpc_url = str(cfg.get("rpc_url") or DEFAULT_RPC_URL)

        def post_payload(payload):
            return post(rpc_url, payload)

        mint_account = _fetch_mint_account(mint, post_payload)
    report = _compact_report(jupiter, rugcheck, mint_account)
    reasons = _evaluate_checks(jupiter, rugcheck, cfg, now_ms, mint_account)
    verdict = _verdict(mint, not reasons, reasons, now_ms, report)
    _cache_put(verdict, cfg)
    return verdict


def evaluate_token(mint, *, http=None, rpc_post=None, now_ms=None, config=None):
    try:
        return _evaluate_token_impl(mint, http=http, rpc_post=rpc_post, now_ms=now_ms, config=config)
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
