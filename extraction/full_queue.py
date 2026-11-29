"""Durable local queue of vault Markdown records for the optional import.

``prepare`` is local only: it exports the vault's Markdown into a SQLite
queue, groups exact duplicates, and keeps empty or metadata-only files in a
review list instead of treating them as processed text. ``feed`` pushes the
queue to a Hindsight server and therefore needs ``--allow-network``.
"""

from __future__ import annotations

import argparse
import collections
import datetime
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from . import hindsight_client
from .config import Config, from_env
from .hindsight_client import api
from .records import digest, record

CAPACITY = 64
BATCH = 8
MIN_BODY_CHARS = 20

SCHEMA = """
CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY,sha256 TEXT,
  bytes INTEGER,record_id TEXT,status TEXT);
CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,payload TEXT,hash TEXT,
  status TEXT,operation_id TEXT,error TEXT);
CREATE TABLE IF NOT EXISTS operations(id TEXT PRIMARY KEY,status TEXT,
  count INTEGER);
CREATE TABLE IF NOT EXISTS retry_state(id TEXT PRIMARY KEY,attempts INTEGER,
  next_retry REAL,reason TEXT);
"""
DOC_RE = r"DOC-\d{4}-\d{6}"
CHAIN_RE = r"CHAIN-\d{4}-\d{6}"
SNAPSHOT_RE = re.compile(r"wiki/document-snapshots/(" + DOC_RE + r")\.md")
FIELD_TAGS = [
    ("author_person", "author"),
    ("author_authority", "author_org"),
    ("target_authority", "addressee_org"),
    ("target_addressee", "addressee"),
]
UNSET_MARKERS = ["not_", "unknown", "не указан", "вероят", "multiple_"]


def connect(work_root: Path | str) -> sqlite3.Connection:
    """Open (creating if needed) the queue database under the work dir."""
    root = Path(work_root)
    root.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(root / "full-queue.sqlite", timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(SCHEMA)
    return c


def front(text: str) -> tuple[dict[str, Any], str]:
    """Split YAML front matter from the body; malformed YAML keeps the text."""
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    try:
        meta = yaml.safe_load(parts[1])
    except yaml.YAMLError:
        return {}, text
    return (meta if isinstance(meta, dict) else {}), parts[2].strip()


def val(v: object) -> bool:
    """A front-matter value usable as a tag: set, and not an 'unknown' marker."""
    s = str(v).strip()
    return (
        bool(s)
        and s not in ["None", "False", "True"]
        and not any(x in s.casefold() for x in UNSET_MARKERS)
    )


def export_markdown(vault_root: Path | str) -> dict[str, Any]:
    """Read-only inventory of ``wiki`` and ``raw`` Markdown (no symlinks)."""
    root = Path(vault_root)
    result: dict[str, Any] = {
        "vault": "local-vault",
        "exported_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "files": [],
        "skipped_symlinks": [],
    }
    for folder in ["wiki", "raw"]:
        base = root / folder
        if not base.is_dir():
            continue
        for parent, dirs, names in os.walk(base, followlinks=False):
            dirs.sort()
            for d in dirs:
                p = Path(parent) / d
                if p.is_symlink():
                    result["skipped_symlinks"].append(p.relative_to(root).as_posix())
            for name in sorted(names):
                p = Path(parent) / name
                if p.suffix.lower() != ".md":
                    continue
                if p.is_symlink():
                    result["skipped_symlinks"].append(p.relative_to(root).as_posix())
                    continue
                before = p.stat()
                data = p.read_bytes()
                after = p.stat()
                if (before.st_mtime_ns, before.st_size) != (
                    after.st_mtime_ns,
                    after.st_size,
                ):
                    raise RuntimeError("Source changed during export: " + str(p))
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    text = data.decode("utf-8-sig", errors="replace")
                result["files"].append(
                    {
                        "path": p.relative_to(root).as_posix(),
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "bytes": len(data),
                        "mtime_ns": after.st_mtime_ns,
                        "text": text,
                    }
                )
    return result


def _snapshot_values(m: dict[str, Any]) -> dict[str, Any]:
    values: dict[str, Any] = {"review": "required"}
    if val(m.get("document_kind", "")):
        values["kind"] = str(m["document_kind"])
    chains = m.get("chain_ids", [])
    if isinstance(chains, str):
        chains = re.findall(CHAIN_RE, chains)
    if isinstance(chains, list):
        values["chain"] = [
            s for s in chains if isinstance(s, str) and re.fullmatch(CHAIN_RE, s)
        ]
    for field, tag in FIELD_TAGS:
        if val(m.get(field, "")):
            values[tag] = str(m[field])
    date_text = str(m.get("document_date", ""))
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
        try:
            datetime.date.fromisoformat(date_text)
            values["document_date"] = date_text
        except ValueError:
            pass
    return values


def prepare(
    work_root: Path | str,
    export: dict[str, Any],
    c: sqlite3.Connection | None = None,
) -> dict[str, Any]:
    """Map exported Markdown to queue records. Local only; no network."""
    c = c or connect(work_root)
    groups: dict[tuple, list] = collections.defaultdict(list)
    empty = []
    for f in export["files"]:
        m, body = front(f["text"])
        if len(body.strip()) < MIN_BODY_CHARS:
            empty.append(f)
            continue
        snap = SNAPSHOT_RE.fullmatch(f["path"])
        if snap:
            group: tuple = ("snapshot", snap[1])
        elif f["path"].startswith("raw/"):
            refs = tuple(
                sorted(
                    set(
                        re.findall(
                            DOC_RE, str(m.get("doc_id", m.get("document_id", "")))
                        )
                    )
                )
            )
            group = ("raw", refs, hashlib.sha256(body.encode()).hexdigest())
        else:
            group = ("wiki", f["path"])
        groups[group].append((f, m, body))
    for group, members in groups.items():
        f, m, body = sorted(members, key=lambda x: x[0]["path"])[0]
        aliases = [a["path"] for a, _, _ in members]
        values: dict[str, Any] = {"review": "required"}
        if group[0] == "snapshot":
            doc, typ = group[1], "registry"
            values = _snapshot_values(m)
        elif group[0] == "raw":
            refs = group[1]
            if len(refs) == 1:
                doc = refs[0]
            else:
                doc = "RAW-" + hashlib.sha256(aliases[0].encode()).hexdigest()[:24]
            typ = "source"
        else:
            doc = "WIKI-" + hashlib.sha256(f["path"].encode()).hexdigest()[:24]
            typ, values["kind"] = "registry", "wiki_reference"
        suffix = "" if group[0] == "snapshot" else (
            ":" + hashlib.sha256(aliases[0].encode()).hexdigest()[:16]
        )
        item = record(
            doc,
            typ,
            f["text"] if group[0] != "raw" else body,
            values,
            {
                "source_path": f["path"],
                "source_aliases": json.dumps(aliases, ensure_ascii=False),
                "source_sha256": f["sha256"],
                "vault": export["vault"],
                "exported_at": export["exported_at"],
                "source_metadata": json.dumps(m, ensure_ascii=False, default=str),
                "classification": "imported_unreviewed",
                "provisional_id": str(doc.startswith(("RAW-", "WIKI-"))),
            },
            [],
            suffix,
        )
        if not item["observation_scopes"]:
            item.pop("observation_scopes")
        c.execute(
            "INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,?)",
            (
                item["document_id"],
                json.dumps(item, ensure_ascii=False),
                digest(item),
                "queued",
                None,
                None,
            ),
        )
        for a, _, _ in members:
            c.execute(
                "INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)",
                (a["path"], a["sha256"], a["bytes"], item["document_id"], "mapped"),
            )
    for f in empty:
        c.execute(
            "INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)",
            (
                f["path"],
                f["sha256"],
                f["bytes"],
                None,
                "empty_or_metadata_only_review",
            ),
        )
    c.commit()
    report = {
        "files": c.execute("select count(*) from files").fetchone()[0],
        "records": c.execute("select count(*) from records").fetchone()[0],
        "files_by_status": dict(
            c.execute("select status,count(*) from files group by status")
        ),
        "records_by_status": dict(
            c.execute("select status,count(*) from records group by status")
        ),
    }
    (Path(work_root) / "full-inventory.json").write_text(json.dumps(report, indent=2))
    return report


def _memories() -> str:
    return hindsight_client.bank_path("/memories")


def dispatch(c: sqlite3.Connection, work_root: Path | str | None = None) -> None:
    """Segment, hold, then submit queued records within the server cap."""
    from .curation import assert_items, hold_queued, policy
    from .segments import segment_queued

    root = Path(work_root) if work_root is not None else None
    rules = policy(root)
    segment_queued(c)
    hold_queued(c, rules)
    # Recover any uncertain acknowledgement without creating a new operation.
    for op in c.execute("select id from operations where status='prepared'").fetchall():
        rows = c.execute(
            "select payload from records where operation_id=? order by rowid",
            (op["id"],),
        ).fetchall()
        items = [json.loads(r["payload"]) for r in rows]
        assert_items(items, rules, c)
        api("POST", _memories(), {"items": items, "async": True, "operation_id": op["id"]})
        c.execute("update operations set status='submitted' where id=?", (op["id"],))
        c.execute(
            "update records set status='submitted' where operation_id=?", (op["id"],)
        )
        c.commit()
    inflight = c.execute(
        "select count(*) from records where status='submitted'"
    ).fetchone()[0]
    priority: list[str] = []
    if root is not None and (root / "priority-records.json").exists():
        priority = json.loads((root / "priority-records.json").read_text())
    if (
        not isinstance(priority, list)
        or len(priority) > 100
        or not all(isinstance(x, str) for x in priority)
    ):
        raise ValueError("Priority list must contain at most 100 record IDs")
    while inflight < CAPACITY:
        limit = min(BATCH, CAPACITY - inflight)
        if priority:
            marks = ",".join("?" for _ in priority)
            rows = c.execute(
                "select id,payload,hash from records where status='queued'"
                " order by CASE WHEN id IN (" + marks + ") THEN 0 ELSE 1 END,"
                "rowid limit ?",
                (*priority, limit),
            ).fetchall()
        else:
            rows = c.execute(
                "select id,payload,hash from records where status='queued'"
                " order by rowid limit ?",
                (limit,),
            ).fetchall()
        if not rows:
            break
        payload = [json.loads(r["payload"]) for r in rows]
        assert_items(payload, rules, c)
        op = str(uuid.uuid5(uuid.NAMESPACE_URL, "gta-full:" + digest(payload)))
        c.execute("insert or ignore into operations values(?,?,?)", (op, "prepared", len(rows)))
        c.executemany(
            "update records set status='prepared',operation_id=? where id=?",
            [(op, r["id"]) for r in rows],
        )
        c.commit()
        # State is committed before calling: a lost response is recovered
        # later with the same operation ID.
        api("POST", _memories(), {"items": payload, "async": True, "operation_id": op})
        c.execute("update operations set status='submitted' where id=?", (op,))
        c.execute("update records set status='submitted' where operation_id=?", (op,))
        c.commit()
        inflight += len(rows)
        print("submitted", len(rows), "records; server backlog", inflight, flush=True)


def _poll_operations(c: sqlite3.Connection) -> None:
    ops = c.execute(
        "select id from operations where status in"
        " ('submitted','pending','processing')"
    ).fetchall()
    for op in ops:
        r = api("GET", hindsight_client.bank_path("/operations/") + op["id"])
        s = r["status"]
        c.execute("update operations set status=? where id=?", (s, op["id"]))
        if s in ["completed", "failed", "cancelled", "not_found"]:
            c.execute("update records set status=? where operation_id=?", (s, op["id"]))
            if s != "completed":
                _defer_failed(c, op["id"], r)
        c.commit()


def _defer_failed(c: sqlite3.Connection, op_id: str, r: dict[str, Any]) -> None:
    payloads = c.execute(
        "select payload from records where operation_id=?", (op_id,)
    ).fetchall()
    oversized = any(len(json.loads(row[0])["content"]) > 24000 for row in payloads)
    if oversized and "wall-clock limit" in str(r.get("error_message", "")):
        c.execute("update operations set status='repacked' where id=?", (op_id,))
        c.execute(
            "update records set status='queued',operation_id=NULL"
            " where operation_id=?",
            (op_id,),
        )
        return
    row = c.execute("select attempts from retry_state where id=?", (op_id,)).fetchone()
    attempts = row[0] if row else 0
    error = str(r.get("error_message", "")).lower()
    quota = any(x in error for x in ["429", "quota", "usage_limit", "rate limit"])
    wait = 7200 if quota else 600
    c.execute(
        "insert or replace into retry_state values(?,?,?,?)",
        (op_id, attempts, time.time() + wait, "quota" if quota else "operation_failure"),
    )
    target = "retry_wait" if attempts < 3 else "needs_review"
    c.execute("update operations set status=? where id=?", (target, op_id))
    c.execute("update records set status=? where operation_id=?", (target, op_id))
    print("operation deferred", target, flush=True)


def _retry_due(c: sqlite3.Connection, work_root: Path | None) -> None:
    from .curation import assert_items, policy

    due = c.execute(
        "select r.id,r.attempts from retry_state r join operations o on"
        " o.id=r.id where o.status='retry_wait' and r.next_retry<=?",
        (time.time(),),
    ).fetchall()
    for retry in due:
        assert_items(
            [
                json.loads(r[0])
                for r in c.execute(
                    "select payload from records where operation_id=?", (retry["id"],)
                )
            ],
            policy(work_root),
            c,
        )
        active = c.execute(
            "select count(*) from records where status in ('submitted','prepared')"
        ).fetchone()[0]
        size = c.execute(
            "select count(*) from records where operation_id=?", (retry["id"],)
        ).fetchone()[0]
        if active + size > CAPACITY:
            continue
        api("POST", hindsight_client.bank_path("/operations/") + retry["id"] + "/retry", {})
        c.execute("update retry_state set attempts=attempts+1 where id=?", (retry["id"],))
        c.execute("update operations set status='submitted' where id=?", (retry["id"],))
        c.execute(
            "update records set status='submitted' where operation_id=?", (retry["id"],)
        )
        c.commit()


def feed(
    work_root: Path | str,
    *,
    provider_check: Callable[[], None] | None = None,
    poll_seconds: float = 30,
) -> None:
    """Push the queue to Hindsight until nothing is pending (needs opt-in)."""
    from .dedupe import reconcile

    root = Path(work_root)
    lock = (root / "full-feeder.lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    c = connect(root)
    while True:
        if provider_check is not None:
            provider_check()
        _poll_operations(c)
        _retry_due(c, root)
        dispatch(c, root)
        reconcile(c)
        counts = dict(c.execute("select status,count(*) from records group by status"))
        print(json.dumps(counts), flush=True)
        pending = ["queued", "prepared", "submitted", "retry_wait", "alias_wait"]
        if not any(counts.get(k, 0) for k in pending):
            break
        time.sleep(poll_seconds)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "feed"])
    p.add_argument("--vault")
    p.add_argument("--work")
    p.add_argument(
        "--allow-network",
        action="store_true",
        help="Required for feed: sends document text to the configured server.",
    )
    a = p.parse_args(argv)
    cfg: Config = from_env(vault=a.vault, work=a.work)
    if a.action == "prepare":
        print(json.dumps(prepare(cfg.work_root, export_markdown(cfg.vault_root))))
        return 0
    if not a.allow_network:
        p.error("feed sends document text to a server; pass --allow-network")
    hindsight_client.allow_network()
    feed(cfg.work_root)
    return 0


if __name__ == "__main__":
    sys.exit(main())
