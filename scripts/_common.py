#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, sys, time, os, urllib.request, urllib.parse, math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

def now_ms() -> int:
    return int(time.time() * 1000)

def load_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists() or p.stat().st_size == 0:
        return default
    text = p.read_text(encoding='utf-8')
    if not text.strip():
        return default
    if p.suffix == '.jsonl':
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return json.loads(text)

def write_json(path: str | Path, data: Any) -> None:
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n', encoding='utf-8')

def append_jsonl(path: str | Path, data: Any) -> None:
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('a', encoding='utf-8') as f:
        f.write(json.dumps(data, sort_keys=True, separators=(',', ':')) + '\n')

def emit(ok: bool, action: str, request: dict, data: Any = None, error: str | None = None) -> None:
    out = {'ok': ok, 'action': action, 'request': request, 'ts_ms': now_ms()}
    if ok:
        out['data'] = data
    else:
        out['error'] = error or 'unknown_error'
    print(json.dumps(out, indent=2, sort_keys=True))

def select_fields(obj: Any, fields: str | None) -> Any:
    if not fields:
        return obj
    wanted = [x.strip() for x in fields.split(',') if x.strip()]
    def pick(row):
        if not isinstance(row, dict):
            return row
        return {k: row.get(k) for k in wanted if k in row}
    if isinstance(obj, list):
        return [pick(x) for x in obj]
    return pick(obj)

def get_by_dotted(row: dict, key: str, default=None):
    cur = row
    for part in key.split('.'):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur

def coerce_scalar(v: str):
    if v.lower() in ('true','false'):
        return v.lower() == 'true'
    if v.lower() in ('null','none'):
        return None
    try:
        if '.' in v:
            return float(v)
        return int(v)
    except ValueError:
        return v

def apply_where(rows: list[dict], clauses: list[str]) -> list[dict]:
    # Clause form: key:op:value where op is eq,ne,gt,gte,lt,lte,contains,exists
    def match(row, clause):
        try:
            key, op, raw = clause.split(':', 2)
        except ValueError:
            raise ValueError(f'Bad --where clause {clause!r}; expected key:op:value')
        val = get_by_dotted(row, key)
        target = coerce_scalar(raw)
        if op == 'exists': return val is not None
        if op == 'eq': return val == target
        if op == 'ne': return val != target
        if op == 'contains': return target in val if isinstance(val, (list, str)) else False
        if op in ('gt','gte','lt','lte'):
            try:
                a, b = float(val), float(target)
            except (TypeError, ValueError):
                return False
            return {'gt': a > b, 'gte': a >= b, 'lt': a < b, 'lte': a <= b}[op]
        raise ValueError(f'Unsupported where op {op!r}')
    out = rows
    for clause in clauses:
        out = [r for r in out if match(r, clause)]
    return out

def ensure_list(data: Any) -> list:
    if data is None:
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ('items','positions','candidates','data','rows'):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    raise ValueError('Expected JSON object or array')
