"""Lossless bounded retain units. Parent payloads and mappings are kept."""

from __future__ import annotations

import copy
import hashlib
import json
import sqlite3
from typing import Any

from .records import digest

LIMIT = 12000
QUEUED_MAX_PAYLOAD = 24000


def parts(item: dict[str, Any]) -> list[dict[str, Any]]:
    """Split one record into parts of at most LIMIT characters, losslessly."""
    text = item["content"]
    count = (len(text) + LIMIT - 1) // LIMIT
    parent_hash = hashlib.sha256(text.encode()).hexdigest()
    out = []
    for number, start in enumerate(range(0, len(text), LIMIT), 1):
        part = copy.deepcopy(item)
        part["document_id"] = item["document_id"] + f":part:{number:05}"
        part["content"] = text[start : start + LIMIT]
        part["metadata"].update(
            parent_record_id=item["document_id"],
            part_number=str(number),
            part_count=str(count),
            character_start=str(start),
            character_end=str(min(start + LIMIT, len(text))),
            parent_content_sha256=parent_hash,
        )
        part["context"] += (
            f" Source part {number}/{count}; adjacent parts share"
            " parent_record_id. This fragment alone is not the complete"
            " document."
        )
        out.append(part)
    return out


def segment_queued(c: sqlite3.Connection) -> int:
    """Queue child parts of oversized records; mark the parent ``segmented``."""
    count = 0
    rows = c.execute(
        "select id,payload from records where status='queued'"
        " and length(payload)>?",
        (QUEUED_MAX_PAYLOAD,),
    ).fetchall()
    for row in rows:
        item = json.loads(row[1])
        if len(item["content"]) <= QUEUED_MAX_PAYLOAD:
            continue
        for part in parts(item):
            c.execute(
                "INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,?)",
                (
                    part["document_id"],
                    json.dumps(part, ensure_ascii=False),
                    digest(part),
                    "queued",
                    None,
                    None,
                ),
            )
        c.execute(
            "update records set status='segmented',error=? where id=?",
            ("Retained locally; lossless child parts queued", row[0]),
        )
        count += 1
    c.commit()
    return count
