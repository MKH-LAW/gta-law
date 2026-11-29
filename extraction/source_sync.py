"""Idempotently admit newly arrived source files into the local queue.

Scans the sources tree, compares size and mtime with the last run, extracts
only new or changed files, and queues text that is a successful read
(``ok``). Anything else is held for review and written to a recovery list;
``needs_ocr`` files feed the OCR step. Nothing is written beside a source
file and nothing uses the network.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sqlite3
import sys
from typing import Any

from . import status as st
from .config import Config, from_env
from .full_queue import connect
from .local_source_extraction import extract_logical, inventory
from .ocr_engine import atomic_json
from .records import digest, record

SYNC_SCHEMA = """CREATE TABLE IF NOT EXISTS source_sync_files (
    path TEXT PRIMARY KEY, sha256 TEXT, bytes INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL, record_id TEXT, status TEXT NOT NULL,
    first_seen_at TEXT NOT NULL, updated_at TEXT NOT NULL, error TEXT
)"""


def initialize_schema(connection: sqlite3.Connection) -> None:
    connection.execute(SYNC_SCHEMA)
    connection.commit()


def source_record(item: dict[str, Any]) -> dict[str, Any]:
    source_path = item["path"]
    source_hash = item["sha256"]
    source_id = "RAW-" + hashlib.sha256(source_path.encode()).hexdigest()[:24]
    return record(
        source_id,
        "source",
        item["text"],
        {"review": "required"},
        {
            "source_path": source_path,
            "source_aliases": json.dumps([source_path], ensure_ascii=False),
            "source_sha256": source_hash,
            "source_bytes": item["bytes"],
            "source_mtime_ns": item["mtime_ns"],
            "extraction_method": item.get("extraction_method", "unknown"),
            "classification": "imported_unreviewed",
            "provisional_id": "true",
            "source_sync": "incremental",
        },
        [],
        ":" + source_hash[:16],
    )


def sync(
    cfg: Config,
    bootstrap_after_ns: int | None = None,
    retry_needs_text: bool = False,
) -> dict[str, Any]:
    reports = cfg.work_root / "source-sync-reports"
    reports.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    files = inventory(cfg)
    connection = connect(cfg.work_root)
    initialize_schema(connection)
    previous = {
        row["path"]: row for row in connection.execute("SELECT * FROM source_sync_files")
    }
    candidates: list[dict[str, Any]] = []
    baseline = 0
    for item in files:
        row = previous.get(item["path"])
        changed = row is not None and (
            row["bytes"] != item["bytes"] or row["mtime_ns"] != item["mtime_ns"]
        )
        if (
            row is None
            and bootstrap_after_ns is not None
            and item["mtime_ns"] <= bootstrap_after_ns
        ):
            connection.execute(
                "INSERT INTO source_sync_files VALUES(?,?,?,?,?,?,?,?,?)",
                (item["path"], None, item["bytes"], item["mtime_ns"], None,
                 "baseline_unverified", now, now, None),
            )
            baseline += 1
        elif (
            row is None
            or changed
            or (retry_needs_text and row["status"] == "needs_text_review")
        ):
            candidates.append(item)
    connection.commit()

    admitted = held = 0
    needs_ocr: list[dict[str, Any]] = []
    for candidate in candidates:
        path = candidate["path"]
        try:
            result = extract_logical(cfg, path)
            result_status = result["status"]
            error = None if result_status == st.OK else result_status
            sha = result.get("sha256")
            size = result.get("bytes", candidate["bytes"])
            mtime = result.get("mtime_ns", candidate["mtime_ns"])
        except (OSError, ValueError, RuntimeError) as err:
            result, result_status, error = {}, st.FAILED, type(err).__name__
            sha, size, mtime = None, candidate["bytes"], candidate["mtime_ns"]
        if not st.is_successful_read(result_status):
            connection.execute(
                "INSERT OR REPLACE INTO source_sync_files VALUES(?,?,?,?,?,?,?,?,?)",
                (path, sha, size, mtime, None, "needs_text_review", now, now, error),
            )
            held += 1
            if result_status == st.NEEDS_OCR and sha:
                needs_ocr.append(
                    {
                        "original_path": path,
                        "original_sha256": sha,
                        "status": st.NEEDS_OCR,
                        "source_unchanged": True,
                        "doc_id": "",
                    }
                )
            continue
        item = {**candidate, **result}
        payload = source_record(item)
        record_id = payload["document_id"]
        connection.execute(
            "INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,?)",
            (record_id, json.dumps(payload, ensure_ascii=False), digest(payload),
             "queued", None, None),
        )
        connection.execute(
            "INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)",
            (path, sha, size, record_id, "source_sync_mapped"),
        )
        connection.execute(
            "INSERT OR REPLACE INTO source_sync_files VALUES(?,?,?,?,?,?,?,?,?)",
            (path, sha, size, mtime, record_id, "queued", now, now, None),
        )
        admitted += 1
    connection.commit()
    if needs_ocr:
        atomic_json(cfg.recovery_dir / "sync-needs-ocr.json", needs_ocr)
    report = {
        "at": now,
        "inventory_files": len(files),
        "baseline": baseline,
        "candidates": len(candidates),
        "admitted": admitted,
        "needs_text_review": held,
        "needs_ocr": len(needs_ocr),
    }
    stamp = dt.datetime.now().astimezone().strftime("%Y-%m-%d")
    atomic_json(reports / f"{stamp}.json", report)
    atomic_json(reports / "latest.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["sync"])
    p.add_argument("--vault")
    p.add_argument("--sources")
    p.add_argument("--work")
    p.add_argument("--bootstrap-after-ns", type=int)
    p.add_argument("--retry-needs-text", action="store_true")
    a = p.parse_args(argv)
    cfg = from_env(vault=a.vault, sources=a.sources, work=a.work)
    print(json.dumps(sync(cfg, a.bootstrap_after_ns, a.retry_needs_text)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
