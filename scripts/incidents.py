#!/usr/bin/env python3
"""Durable incident records for operational alerts (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path

DEFAULT_INCIDENTS_PATH = "state/incidents.json"
MAX_INCIDENTS = 50
MAX_MESSAGE_LEN = 500
STATUS_OPEN = "open"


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


def incidents_path(root: Path) -> Path:
    return root / DEFAULT_INCIDENTS_PATH


def _incident_id(dedupe_key: str, existing_ids: set[str]) -> str:
    digest = hashlib.sha256(dedupe_key.encode()).hexdigest()[:8]
    candidate = f"INC-{digest}"
    if candidate not in existing_ids:
        return candidate
    for suffix in range(2, 100):
        alt = f"INC-{digest}-{suffix}"
        if alt not in existing_ids:
            return alt
    return f"INC-{digest}-{int(time.time() * 1000)}"


def _bounded(rows: list[dict]) -> list[dict]:
    rows.sort(key=lambda row: int(row.get("last_seen_at_ms") or 0), reverse=True)
    return rows[:MAX_INCIDENTS]


def upsert_incident(
    root: Path,
    *,
    severity: str,
    event: str,
    message: str,
    dedupe_key: str,
    now_ms: int | None = None,
) -> str:
    """Append or update an open incident; returns its id."""
    now = int(now_ms if now_ms is not None else time.time() * 1000)
    path = incidents_path(root)
    store = load_json(path, {"incidents": []})
    rows = store.get("incidents")
    if not isinstance(rows, list):
        rows = []

    bounded_message = str(message)[:MAX_MESSAGE_LEN]
    for row in rows:
        if not isinstance(row, dict):
            continue
        if row.get("dedupe_key") == dedupe_key and row.get("status") == STATUS_OPEN:
            row["last_seen_at_ms"] = now
            row["occurrence_count"] = int(row.get("occurrence_count") or 1) + 1
            row["message"] = bounded_message
            row["severity"] = severity
            row["event"] = event
            write_json(path, {"incidents": _bounded(rows)})
            return str(row["id"])

    existing_ids = {str(row.get("id")) for row in rows if isinstance(row, dict) and row.get("id")}
    incident_id = _incident_id(dedupe_key, existing_ids)
    rows.append(
        {
            "id": incident_id,
            "severity": severity,
            "event": event,
            "message": bounded_message,
            "dedupe_key": dedupe_key,
            "opened_at_ms": now,
            "last_seen_at_ms": now,
            "occurrence_count": 1,
            "status": STATUS_OPEN,
        }
    )
    write_json(path, {"incidents": _bounded(rows)})
    return incident_id
