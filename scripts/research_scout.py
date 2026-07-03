#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_TEXT = ("PRIVATE_KEY", "SOLANA_PRIVATE_KEY", "WALLET_PRIVATE_KEY", "JUPITER_API_KEY")
MAX_FETCH_BYTES = 64_000
MAX_IDEAS_PER_SOURCE = 5
KEYWORDS = ("fee", "yield", "apr", "liquidity", "range", "volatility", "rsi", "macd", "slippage", "rebalance", "impermanent", "dlmm")


def now_ms():
    return int(time.time() * 1000)


def load_json(path, default):
    p = ROOT / path
    try:
        text = p.read_text()
        return json.loads(text) if text.strip() else default
    except Exception:
        return default


def append_jsonl(path, row):
    p = ROOT / path
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as handle:
        handle.write(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n")


def read_existing_ids(path):
    p = ROOT / path
    ids = set()
    if not p.exists():
        return ids
    for line in p.read_text().splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            continue
        if row.get("id"):
            ids.add(row["id"])
    return ids


def clean_text(text):
    safe = html.unescape(str(text)).strip()
    safe = re.sub(r"<[^>]+>", " ", safe)
    safe = re.sub(r"\s+", " ", safe)
    for forbidden in FORBIDDEN_TEXT:
        safe = safe.replace(forbidden, "[redacted-key-name]")
    return re.sub(r"https?://[^\s'\"]+", "[redacted-url]", safe).strip()


def feature_family(text, tags):
    lower = " ".join([text] + list(tags or [])).lower()
    if "fee" in lower or "yield" in lower or "apr" in lower:
        return "fee_velocity"
    if "volatility" in lower or "compression" in lower:
        return "volatility_regime"
    if "rsi" in lower or "macd" in lower:
        return "indicator_context"
    if "range" in lower or "out-of-range" in lower:
        return "range_risk"
    return "market_context"


def candidate_id(source_id, hypothesis):
    return hashlib.sha256(f"{source_id}:{hypothesis}".encode()).hexdigest()[:16]


def ideas_from_local_source(source):
    path = source.get("path")
    if not path:
        return []
    p = Path(path)
    p = p if p.is_absolute() else ROOT / p
    if not p.exists():
        return []
    text = p.read_text(errors="ignore")
    ideas = []
    for raw in text.splitlines():
        line = raw.strip()
        match = re.match(r"^(idea|hypothesis)\s*:\s*(.+)$", line, flags=re.I)
        if match:
            ideas.append(clean_text(match.group(2)))
    return ideas or extract_network_ideas(text)


def fetch_url_text(url, max_bytes=MAX_FETCH_BYTES):
    request = urllib.request.Request(url, headers={"User-Agent": "meteora-agent-research-scout/1.0"})
    with urllib.request.urlopen(request, timeout=15) as response:
        data = response.read(max_bytes)
    return data.decode("utf-8", errors="ignore")


def extract_network_ideas(text):
    ideas = []
    for match in re.finditer(r"<meta[^>]+name=['\"]description['\"][^>]+content=['\"]([^'\"]+)['\"]", text, flags=re.I):
        ideas.append(clean_text(match.group(1)))
    for match in re.finditer(r"<h[1-3][^>]*>(.*?)</h[1-3]>", text, flags=re.I | re.S):
        ideas.append(clean_text(match.group(1)))
    for raw in text.splitlines():
        line = clean_text(raw.lstrip("#-* `>"))
        lower = line.lower()
        if not line or len(line) < 24 or len(line) > 220:
            continue
        if any(skip in lower for skip in ("npm i ", "import ", "const ", "await ", "```", "http://", "https://", "dlmmpool.", "function ", "for (", "=>", "//")):
            continue
        if lower.startswith(("//", ")", "}", ":", "[")) or re.match(r"^\d+\.\s", lower):
            continue
        if any(ch in line for ch in (";", "{", "}")):
            continue
        if re.match(r"^(idea|hypothesis|strategy|signal|feature|risk|yield|fee)\s*[:\-]", lower) or any(k in lower for k in KEYWORDS):
            ideas.append(line)
    deduped = []
    seen = set()
    for idea in ideas:
        if not idea or idea.lower() in seen:
            continue
        seen.add(idea.lower())
        deduped.append(idea[:240])
        if len(deduped) >= MAX_IDEAS_PER_SOURCE:
            break
    return deduped


def source_ideas(source, allow_network):
    if source.get("extract") is False:
        return [], "skipped_extract_disabled", None
    if source.get("url"):
        if not allow_network:
            return [], "skipped_network", None
        try:
            return extract_network_ideas(fetch_url_text(source["url"])), "network", None
        except Exception as exc:
            return [], "network_error", f"{type(exc).__name__}: {clean_text(exc)}"[:180]
    return ideas_from_local_source(source), "local", None


def run_once(sources_path="research/sources.json", out_path="research/candidates.jsonl", allow_network=False):
    cfg = load_json(Path(sources_path), {"sources": []})
    sources = cfg.get("sources") if isinstance(cfg, dict) else []
    if not isinstance(sources, list):
        sources = []
    existing = read_existing_ids(Path(out_path))
    appended = []
    skipped_network = 0
    skipped_missing = 0
    network_errors = []
    for source in sources:
        if not isinstance(source, dict):
            continue
        ideas, mode, error = source_ideas(source, allow_network)
        if mode == "skipped_network":
            skipped_network += 1
            continue
        if mode == "skipped_extract_disabled":
            skipped_missing += 1
            continue
        if mode == "network_error":
            network_errors.append({"source_id": source.get("id"), "error": error})
            continue
        if not ideas:
            skipped_missing += 1
        for idea in ideas:
            sid = str(source.get("id") or "unknown")
            cid = candidate_id(sid, idea)
            if cid in existing:
                continue
            row = {
                "id": cid,
                "source_id": sid,
                "source_title": clean_text(source.get("title") or sid),
                "discovered_at_ms": now_ms(),
                "status": "candidate",
                "promotion_status": "unreviewed",
                "hypothesis": idea,
                "feature_family": feature_family(idea, source.get("tags") or []),
                "tags": list(source.get("tags") or []),
                "evidence": {"kind": "curated_url_extract" if mode == "network" else "curated_source_line", "network_used": mode == "network"},
            }
            append_jsonl(Path(out_path), row)
            existing.add(cid)
            appended.append(row)
    status = "network_errors" if network_errors and not appended else ("completed" if sources else "no_sources")
    return {
        "ok": True,
        "status": status,
        "sources": len(sources),
        "appended": len(appended),
        "skipped_network": skipped_network,
        "skipped_missing": skipped_missing,
        "network_errors": len(network_errors),
        "network_error_details": network_errors[:5],
        "candidates": appended,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", default="research/sources.json")
    parser.add_argument("--out", default="research/candidates.jsonl")
    parser.add_argument("--allow-network", action="store_true")
    parser.add_argument("--print-summary", action="store_true")
    args = parser.parse_args()
    result = run_once(args.sources, args.out, allow_network=args.allow_network)
    print(json.dumps(result if args.print_summary else {"ok": result["ok"], "status": result["status"], "appended": result["appended"], "network_errors": result["network_errors"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
