"""Source-preserving holds for explicitly audited records.

A curation policy (``curation-policy.json`` in the extraction work dir) lists
relations, documents and records a person has found wrong or ambiguous. Queued
records that match are put on ``review_hold`` instead of being submitted;
nothing is deleted and payloads stay byte-identical.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .config import ENV_VAULT, ENV_WORK, from_env


def default_root() -> Path | None:
    """Extraction work dir from the environment; None when none is set."""
    work = os.environ.get(ENV_WORK)
    if work:
        return Path(work).expanduser()
    if os.environ.get(ENV_VAULT):
        return from_env().work_root
    return None


def policy(root: Path | str | None = None) -> dict[str, Any]:
    base = Path(root) if root is not None else default_root()
    path = base / "curation-policy.json" if base is not None else None
    if path is None or not path.exists():
        return {"relations": {}, "blocked_documents": []}
    value = json.loads(path.read_text())
    if (
        value.get("version") != 1
        or not isinstance(value.get("relations"), dict)
        or not isinstance(value.get("blocked_documents"), list)
    ):
        raise ValueError("Invalid curation policy; import refused")
    blocked_records = value.get("blocked_records", [])
    if not isinstance(blocked_records, list) or any(
        not isinstance(x, str) or not x for x in blocked_records
    ):
        raise ValueError("Invalid blocked record IDs; import refused")
    return value


def has_nul(value: Any) -> bool:
    if isinstance(value, str):
        return "\x00" in value
    if isinstance(value, dict):
        return any(has_nul(k) or has_nul(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return any(has_nul(v) for v in value)
    return False


def _pair_hit(text: str, rules: Mapping[str, Any]) -> str | None:
    for pair in rules.get("blocked_reference_pairs", []):
        if any(all(token in line for token in pair) for line in text.splitlines()):
            return "audited_reference_pair:" + "/".join(pair)
    return None


def reason(
    item: dict[str, Any],
    rules: Mapping[str, Any],
    connection: sqlite3.Connection | None = None,
) -> str | None:
    """Why this record must be held, or None if no audited rule matches."""
    # PostgreSQL text/JSONB cannot represent NUL; keep the source in quarantine.
    if has_nul(item):
        return "unsupported_nul_source_review"
    meta = item.get("metadata", item.get("document_metadata", {})) or {}
    rid = item.get("document_id", item.get("id", ""))
    for blocked in rules.get("blocked_records", []):
        if (
            rid == blocked
            or rid.startswith(blocked + ":part:")
            or meta.get("parent_record_id") == blocked
        ):
            return "source_identity_review:" + blocked
    if ":source" in rid or "record:source" in (item.get("tags") or []):
        source_path = str(meta.get("source_path", "")).replace("\\", "/")
        if source_path.rsplit("/", 1)[-1].startswith("~$"):
            return "office_owner_file_review"
    for doc in rules["blocked_documents"]:
        if rid == doc or rid.startswith(doc + ":"):
            return "document_identity_review:" + doc
    text = item.get("content", item.get("original_text", "")) or ""
    identifiers = list(rules["relations"])
    is_registry = ":registry" in rid or "record:registry" in (item.get("tags") or [])
    if is_registry:
        identifiers += rules["blocked_documents"]
        for doc in rules["blocked_documents"]:
            if doc in text:
                return "document_identity_reference_review:" + doc
        hit = _pair_hit(text, rules)
        if hit:
            return hit
    for rel in rules["relations"]:
        if rel in text or rel in rid:
            return "relation_curation:" + rel
    # Inspect the complete lines intersecting a part, not just the split token.
    if connection is not None and meta.get("parent_record_id"):
        row = connection.execute(
            "select payload from records where id=?", (meta["parent_record_id"],)
        ).fetchone()
        if row:
            parent = json.loads(row[0])["content"]
            start, end = int(meta["character_start"]), int(meta["character_end"])
            start = parent.rfind("\n", 0, start) + 1
            endline = parent.find("\n", end)
            text = parent[start : endline if endline >= 0 else len(parent)]
            for rel in identifiers:
                if rel in text:
                    return "relation_curation:" + rel
            if is_registry:
                return _pair_hit(text, rules)
    return None


def hold_queued(connection: sqlite3.Connection, rules: Mapping[str, Any]) -> int:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS curation_holds (id TEXT PRIMARY KEY,"
        " prior_status TEXT, reason TEXT, held_at TEXT DEFAULT CURRENT_TIMESTAMP)"
    )
    count = 0
    rows = connection.execute(
        "select id,payload,status from records where status='queued'"
    ).fetchall()
    for row in rows:
        why = reason(json.loads(row[1]), rules, connection)
        if why:
            connection.execute(
                "INSERT OR IGNORE INTO curation_holds(id,prior_status,reason)"
                " VALUES(?,?,?)",
                (row[0], row[2], why),
            )
            connection.execute(
                "update records set status='review_hold',error=? where id=?",
                (why, row[0]),
            )
            count += 1
    connection.commit()
    return count


def assert_items(
    items: list[dict[str, Any]],
    rules: Mapping[str, Any] | None = None,
    connection: sqlite3.Connection | None = None,
) -> None:
    """Raise before any submission if an item matches an audited rule."""
    rules = policy() if rules is None else rules
    for item in items:
        why = reason(item, rules, connection)
        if why:
            raise ValueError("Curation hold: " + why)
