"""Share extraction only for identical text AND identical semantic scope.

Records with identical text but a different document, review tag, number
role or non-provenance metadata are never merged. Aliases stay in the queue
and are marked ``alias_completed`` only after the canonical record completes.
"""

from __future__ import annotations

import collections
import hashlib
import json
import sqlite3
from typing import Any

from .records import digest

PROVENANCE_KEYS = frozenset(
    {
        "source_path",
        "source_aliases",
        "source_sha256",
        "parent_record_id",
        "parent_content_sha256",
        "snapshot_path",
        "extraction_source_variants",
    }
)
ALIAS_TABLE = (
    "CREATE TABLE IF NOT EXISTS record_aliases(alias_id TEXT PRIMARY KEY,"
    "canonical_id TEXT NOT NULL,original_hash TEXT NOT NULL)"
)


def signature(item: dict[str, Any]) -> str:
    request = {k: v for k, v in item.items() if k not in ("document_id", "metadata")}
    request["semantic_metadata"] = {
        k: v
        for k, v in item.get("metadata", {}).items()
        if k not in PROVENANCE_KEYS
    }
    return digest(request)


def prepare(c: sqlite3.Connection, apply: bool = False) -> dict[str, Any]:
    c.execute(ALIAS_TABLE)
    groups = collections.defaultdict(list)
    textgroups = collections.defaultdict(list)
    rows = c.execute(
        "select id,payload,hash from records where status='queued' order by rowid"
    )
    for rid, payload, row_hash in rows:
        item = json.loads(payload)
        groups[signature(item)].append((rid, item, row_hash))
        textgroups[hashlib.sha256(item["content"].encode()).hexdigest()].append(rid)
    report: dict[str, Any] = {
        "identical_text_extra": sum(len(x) - 1 for x in textgroups.values()),
        "safe_extra": 0,
        "groups": [],
    }
    for group in groups.values():
        if len(group) < 2:
            continue
        canonical, item, _ = group[0]
        variants = [
            {"record_id": rid, "metadata": p["metadata"]} for rid, p, _h in group
        ]
        report["groups"].append(
            {"canonical": canonical, "aliases": [rid for rid, _p, _h in group[1:]]}
        )
        report["safe_extra"] += len(group) - 1
        if not apply:
            continue
        item["metadata"]["extraction_source_variants"] = json.dumps(
            variants, ensure_ascii=False
        )
        c.execute(
            "UPDATE records SET payload=?,hash=? WHERE id=? AND status='queued'",
            (json.dumps(item, ensure_ascii=False), digest(item), canonical),
        )
        for rid, _p, row_hash in group[1:]:
            c.execute(
                "INSERT INTO record_aliases VALUES(?,?,?)",
                (rid, canonical, row_hash),
            )
            c.execute(
                "UPDATE records SET status='alias_wait',error=?"
                " WHERE id=? AND status='queued'",
                ("Extraction shared with " + canonical, rid),
            )
    if apply:
        c.commit()
    return report


def reconcile(c: sqlite3.Connection) -> None:
    c.execute(ALIAS_TABLE)
    c.execute(
        "UPDATE records SET status='alias_completed' WHERE status='alias_wait'"
        " AND id IN (SELECT a.alias_id FROM record_aliases a JOIN records r"
        " ON r.id=a.canonical_id WHERE r.status='completed')"
    )
    c.commit()
