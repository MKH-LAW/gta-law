#!/usr/bin/env python3
"""Build a local derived SQLite/FTS index from vault document snapshots.

The Obsidian wiki remains canonical. This database is intentionally disposable:
delete it and run this script again to rebuild it from Markdown.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any

import vault_config


SCHEMA_VERSION = "2026-07-29.2"
DEFAULT_BASE_DIR = vault_config.derived_dir() / "local-data"
DEFAULT_OUTPUT = DEFAULT_BASE_DIR / "sqlite" / "court_index.sqlite"
DEFAULT_DUCKDB_OUTPUT = DEFAULT_BASE_DIR / "duckdb" / "court_index.duckdb"
DEFAULT_PARQUET_DIR = DEFAULT_BASE_DIR / "parquet"
DEFAULT_MANIFEST_OUTPUT = DEFAULT_BASE_DIR / "manifest" / "latest.json"
SNAPSHOT_GLOB = vault_config.SNAPSHOT_GLOB
DUCKDB_TABLES = [
    "documents",
    "file_variants",
    "document_chains",
    "document_relationships",
    "source_paths",
    "meta",
]

TEXT_FIELDS = [
    "snapshot_status",
    "document_kind",
    "procedural_role",
    "semantic_role",
    "outcome",
    "next_action",
    "document_date",
    "accounting_date",
    "author_person",
    "author_authority",
    "target_authority",
    "target_addressee",
    "target_person",
    "submission_number",
    "registration_number",
    "related_enforcement_number",
    "current_status",
    "confidence",
]

def parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if value in {"", "null", "Null", "NULL", "~"}:
        return ""
    if value.startswith("[") and value.endswith("]"):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return parsed
        except json.JSONDecodeError:
            return [
                parse_scalar(item)
                for item in value[1:-1].split(",")
                if item.strip()
            ]
    if value == "[]":
        return []
    if value in {"true", "True"}:
        return True
    if value in {"false", "False"}:
        return False
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    if not text.startswith("---\n"):
        return {}, text

    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text

    frontmatter = text[4:end]
    body = text[end + 5 :]
    result: dict[str, Any] = {}
    current_key: str | None = None

    for line in frontmatter.splitlines():
        if not line.strip():
            continue
        list_item = re.match(r"^\s*-\s+(.*)$", line)
        if list_item and current_key:
            result.setdefault(current_key, []).append(parse_scalar(list_item.group(1)))
            continue
        key_value = re.match(r"^([A-Za-z0-9_]+):(?:\s*(.*))?$", line)
        if not key_value:
            current_key = None
            continue
        key, raw_value = key_value.groups()
        if raw_value is None or raw_value == "":
            result[key] = []
            current_key = key
        else:
            result[key] = parse_scalar(raw_value)
            current_key = None

    return result, body


def as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip().strip('"').strip("'") for item in value if str(item).strip()]
    if value in {None, ""}:
        return []
    return [str(value)]


def first_heading(body: str, fallback: str) -> str:
    for line in body.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return fallback


def section_text(body: str, section_title: str) -> str:
    lines = body.splitlines()
    capture = False
    collected: list[str] = []
    for line in lines:
        if line.startswith("## "):
            if capture:
                break
            capture = line[3:].strip().casefold() == section_title.casefold()
            continue
        if capture:
            collected.append(line)
    return "\n".join(collected).strip()


def extract_summary(body: str) -> str:
    source = section_text(body, "Суть") or body
    chunks: list[str] = []
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            if chunks:
                break
            continue
        chunks.append(stripped)
        if len(" ".join(chunks)) > 900:
            break
    return " ".join(chunks)[:1000]


def extract_source_paths(text: str) -> list[str]:
    paths: list[str] = []
    patterns = [
        r"`(raw/[^`]+)`",
        r"Source file:\s*(raw/[^\n]+)",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text):
            path = match.group(1).strip().rstrip(".")
            if path not in paths:
                paths.append(path)
    return paths


def extract_variant_rows(document_id: str, text: str, fallback_variant_ids: list[str]) -> list[dict[str, str]]:
    rows: dict[str, dict[str, str]] = {
        variant_id: {
            "variant_id": variant_id,
            "document_id": document_id,
            "file_type": "",
            "signature_status": "",
            "source_path": "",
            "raw_note": "",
        }
        for variant_id in fallback_variant_ids
    }

    for line in text.splitlines():
        match = re.match(r"^\s*-\s*(FILE-\d{4}-\d{6})(?::\s*(.*))?$", line)
        if not match:
            continue
        variant_id, note = match.groups()
        note = note or ""
        path_match = re.search(r"`((?:raw|wiki)/[^`]+)`", note)
        parts = [part.strip() for part in note.split(",")]
        rows[variant_id] = {
            "variant_id": variant_id,
            "document_id": document_id,
            "file_type": parts[0] if parts else "",
            "signature_status": parts[1] if len(parts) > 1 else "",
            "source_path": path_match.group(1) if path_match else "",
            "raw_note": note,
        }

    return list(rows.values())


def read_snapshot(path: Path, root: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    frontmatter, body = parse_frontmatter(text)
    document_id = str(frontmatter.get("document_id") or path.stem).strip('"')
    rel_path = path.relative_to(root).as_posix()
    variant_rows = extract_variant_rows(document_id, text, as_list(frontmatter.get("variant_ids")))
    source_paths = extract_source_paths(text)
    for variant in variant_rows:
        source = variant["source_path"]
        if source and source not in source_paths:
            source_paths.append(source)
    return {
        "document_id": document_id,
        "snapshot_path": rel_path,
        "title": first_heading(body, document_id),
        "summary": extract_summary(body),
        "frontmatter": frontmatter,
        "body": body,
        "full_text": text,
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "source_paths": source_paths,
        "variant_rows": variant_rows,
    }


def create_schema(con: sqlite3.Connection) -> None:
    con.executescript(
        """
        PRAGMA journal_mode = DELETE;
        PRAGMA foreign_keys = ON;

        CREATE TABLE meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE documents (
            document_id TEXT PRIMARY KEY,
            snapshot_path TEXT NOT NULL,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
            snapshot_status TEXT,
            document_kind TEXT,
            procedural_role TEXT,
            semantic_role TEXT,
            outcome TEXT,
            next_action TEXT,
            document_date TEXT,
            accounting_date TEXT,
            author_person TEXT,
            author_authority TEXT,
            target_authority TEXT,
            target_addressee TEXT,
            target_person TEXT,
            submission_number TEXT,
            registration_number TEXT,
            related_enforcement_number TEXT,
            current_status TEXT,
            confidence TEXT,
            needs_review INTEGER,
            chain_ids_json TEXT NOT NULL,
            variant_ids_json TEXT NOT NULL,
            relationship_ids_json TEXT NOT NULL,
            frontmatter_json TEXT NOT NULL,
            full_text TEXT NOT NULL,
            body_sha256 TEXT NOT NULL
        );

        CREATE TABLE document_chains (
            document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
            chain_id TEXT NOT NULL,
            PRIMARY KEY (document_id, chain_id)
        );

        CREATE TABLE document_relationships (
            document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
            relationship_id TEXT NOT NULL,
            PRIMARY KEY (document_id, relationship_id)
        );

        CREATE TABLE file_variants (
            variant_id TEXT NOT NULL,
            document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
            file_type TEXT,
            signature_status TEXT,
            source_path TEXT,
            raw_note TEXT,
            PRIMARY KEY (variant_id, document_id)
        );

        CREATE TABLE source_paths (
            source_path TEXT NOT NULL,
            document_id TEXT NOT NULL REFERENCES documents(document_id) ON DELETE CASCADE,
            PRIMARY KEY (source_path, document_id)
        );

        CREATE VIRTUAL TABLE documents_fts USING fts5(
            document_id UNINDEXED,
            title,
            summary,
            full_text,
            tokenize = 'unicode61 remove_diacritics 2'
        );
        """
    )


def resolve_path(root: Path, path: Path) -> Path:
    return path if path.is_absolute() else root / path


def bool_to_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return int(value)
    if value in {"true", "True", "yes", "1"}:
        return 1
    if value in {"false", "False", "no", "0"}:
        return 0
    return None


def build_index(root: Path, output: Path) -> dict[str, int | str]:
    snapshots = sorted(root.glob(SNAPSHOT_GLOB))
    # A freshly initialised vault has no snapshots yet: build an empty graph.

    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=output.name, suffix=".tmp", dir=output.parent)
    os.close(fd)
    temp_path = Path(temp_name)

    con = sqlite3.connect(temp_path)
    try:
        create_schema(con)

        document_count = 0
        variant_count = 0
        source_path_count = 0
        chain_count = 0
        relationship_count = 0

        for snapshot_path in snapshots:
            snapshot = read_snapshot(snapshot_path, root)
            fm = snapshot["frontmatter"]
            document_id = snapshot["document_id"]
            chain_ids = as_list(fm.get("chain_ids"))
            variant_ids = as_list(fm.get("variant_ids"))
            relationship_ids = as_list(fm.get("relationship_ids"))

            row = {
                "document_id": document_id,
                "snapshot_path": snapshot["snapshot_path"],
                "title": snapshot["title"],
                "summary": snapshot["summary"],
                "needs_review": bool_to_int(fm.get("needs_review")),
                "chain_ids_json": json.dumps(chain_ids, ensure_ascii=False),
                "variant_ids_json": json.dumps(variant_ids, ensure_ascii=False),
                "relationship_ids_json": json.dumps(relationship_ids, ensure_ascii=False),
                "frontmatter_json": json.dumps(fm, ensure_ascii=False, sort_keys=True),
                "full_text": snapshot["full_text"],
                "body_sha256": snapshot["sha256"],
            }
            for field in TEXT_FIELDS:
                row[field] = str(fm.get(field) or "")

            con.execute(
                """
                INSERT INTO documents (
                    document_id, snapshot_path, title, summary,
                    snapshot_status, document_kind, procedural_role, semantic_role,
                    outcome, next_action, document_date, accounting_date,
                    author_person, author_authority, target_authority,
                    target_addressee, target_person, submission_number,
                    registration_number, related_enforcement_number,
                    current_status, confidence, needs_review,
                    chain_ids_json, variant_ids_json, relationship_ids_json,
                    frontmatter_json, full_text, body_sha256
                ) VALUES (
                    :document_id, :snapshot_path, :title, :summary,
                    :snapshot_status, :document_kind, :procedural_role, :semantic_role,
                    :outcome, :next_action, :document_date, :accounting_date,
                    :author_person, :author_authority, :target_authority,
                    :target_addressee, :target_person, :submission_number,
                    :registration_number, :related_enforcement_number,
                    :current_status, :confidence, :needs_review,
                    :chain_ids_json, :variant_ids_json, :relationship_ids_json,
                    :frontmatter_json, :full_text, :body_sha256
                )
                """,
                row,
            )
            con.execute(
                "INSERT INTO documents_fts(document_id, title, summary, full_text) VALUES (?, ?, ?, ?)",
                (document_id, snapshot["title"], snapshot["summary"], snapshot["full_text"]),
            )
            document_count += 1

            for chain_id in chain_ids:
                con.execute(
                    "INSERT OR IGNORE INTO document_chains(document_id, chain_id) VALUES (?, ?)",
                    (document_id, chain_id),
                )
                chain_count += 1
            for relationship_id in relationship_ids:
                con.execute(
                    "INSERT OR IGNORE INTO document_relationships(document_id, relationship_id) VALUES (?, ?)",
                    (document_id, relationship_id),
                )
                relationship_count += 1
            for variant in snapshot["variant_rows"]:
                con.execute(
                    """
                    INSERT OR REPLACE INTO file_variants(
                        variant_id, document_id, file_type, signature_status, source_path, raw_note
                    ) VALUES (:variant_id, :document_id, :file_type, :signature_status, :source_path, :raw_note)
                    """,
                    variant,
                )
                variant_count += 1
            for source_path in snapshot["source_paths"]:
                con.execute(
                    "INSERT OR IGNORE INTO source_paths(source_path, document_id) VALUES (?, ?)",
                    (source_path, document_id),
                )
                source_path_count += 1

        generated_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        meta = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": generated_at,
            "root": root.as_posix(),
            "snapshot_glob": SNAPSHOT_GLOB,
            "documents": str(document_count),
            "file_variants": str(variant_count),
            "source_paths": str(source_path_count),
            "document_chains": str(chain_count),
            "document_relationships": str(relationship_count),
        }
        con.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", meta.items())
        con.commit()
        con.close()
        temp_path.replace(output)
        return meta
    except Exception:
        con.close()
        temp_path.unlink(missing_ok=True)
        raise


def write_manifest(
    root: Path,
    sqlite_output: Path,
    meta: dict[str, int | str],
    duckdb_output: Path | None,
    parquet_dir: Path | None,
    manifest_output: Path | None = None,
) -> None:
    manifest_path = manifest_output or root / DEFAULT_MANIFEST_OUTPUT
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": meta["generated_at"],
        "root": root.as_posix(),
        "canonical_layer": "wiki/document-snapshots/DOC-*.md",
        "derived_layers": {
            "sqlite_fts": sqlite_output.relative_to(root).as_posix()
            if sqlite_output.is_relative_to(root)
            else sqlite_output.as_posix(),
            "duckdb": (
                duckdb_output.relative_to(root).as_posix()
                if duckdb_output and duckdb_output.is_relative_to(root)
                else duckdb_output.as_posix()
                if duckdb_output
                else None
            ),
            "parquet": (
                parquet_dir.relative_to(root).as_posix()
                if parquet_dir and parquet_dir.is_relative_to(root)
                else parquet_dir.as_posix()
                if parquet_dir
                else None
            ),
        },
        "counts": {
            "documents": int(meta["documents"]),
            "file_variants": int(meta["file_variants"]),
            "source_paths": int(meta["source_paths"]),
            "document_chains": int(meta["document_chains"]),
            "document_relationships": int(meta["document_relationships"]),
        },
    }
    manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sqlite_table_schema(con: sqlite3.Connection, table: str) -> list[tuple[str, str]]:
    rows = con.execute(f"PRAGMA table_info({table})").fetchall()
    return [(row[1], row[2] or "TEXT") for row in rows]


def duckdb_type(sqlite_type: str) -> str:
    normalized = sqlite_type.upper()
    if "INT" in normalized:
        return "BIGINT"
    return "VARCHAR"


def quote_ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def build_duckdb_and_parquet(sqlite_output: Path, duckdb_output: Path, parquet_dir: Path | None) -> dict[str, str]:
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB Python package is not installed. Run with: "
            "uv run --with duckdb python tools/build_local_court_index.py --root <vault>"
        ) from exc

    duckdb_output.parent.mkdir(parents=True, exist_ok=True)
    parquet_dir.mkdir(parents=True, exist_ok=True) if parquet_dir else None

    sqlite_con = sqlite3.connect(sqlite_output)
    duck_con = duckdb.connect(duckdb_output.as_posix())
    try:
        for table in DUCKDB_TABLES:
            columns = sqlite_table_schema(sqlite_con, table)
            column_defs = ", ".join(f"{quote_ident(name)} {duckdb_type(type_name)}" for name, type_name in columns)
            duck_con.execute(f"DROP TABLE IF EXISTS {quote_ident(table)}")
            duck_con.execute(f"CREATE TABLE {quote_ident(table)} ({column_defs})")

            names = [name for name, _ in columns]
            placeholders = ", ".join(["?"] * len(names))
            query = f"SELECT {', '.join(quote_ident(name) for name in names)} FROM {quote_ident(table)}"
            rows = sqlite_con.execute(query).fetchall()
            if rows:
                duck_con.executemany(
                    f"INSERT INTO {quote_ident(table)} VALUES ({placeholders})",
                    rows,
                )

            if parquet_dir:
                parquet_path = parquet_dir / f"{table}.parquet"
                duck_con.execute(
                    f"COPY {quote_ident(table)} TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
                    [parquet_path.as_posix()],
                )
        return {
            "duckdb": duckdb_output.as_posix(),
            "parquet": parquet_dir.as_posix() if parquet_dir else "",
        }
    finally:
        duck_con.close()
        sqlite_con.close()


def run_query(output: Path, query: str, limit: int) -> list[sqlite3.Row]:
    return run_match_query(output, build_match_query(query, "any"), limit)


def build_match_query(query: str, match_mode: str) -> str:
    if match_mode == "raw":
        return query

    terms = re.findall(r"[\w]+", query, flags=re.UNICODE)
    if not terms:
        return query
    glue = " OR " if match_mode == "any" else " "
    return glue.join(f"{term}*" for term in terms)


def run_match_query(output: Path, match_query: str, limit: int) -> list[sqlite3.Row]:
    con = sqlite3.connect(output)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(
            """
            SELECT d.document_id, d.document_date, d.document_kind, d.author_authority,
                   d.registration_number, d.title, snippet(documents_fts, 3, '[', ']', ' ... ', 12) AS snippet
            FROM documents_fts
            JOIN documents d ON d.document_id = documents_fts.document_id
            WHERE documents_fts MATCH ?
            ORDER BY bm25(documents_fts)
            LIMIT ?
            """,
            (match_query, limit),
        ).fetchall()
    finally:
        con.close()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build/search the local derived data layer of a vault.")
    parser.add_argument("--root", type=Path, default=None,
        help="Vault root. Defaults to $GTA_VAULT_ROOT, then the current directory.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="SQLite output path.")
    parser.add_argument("--duckdb-output", type=Path, default=DEFAULT_DUCKDB_OUTPUT, help="DuckDB output path.")
    parser.add_argument("--parquet-dir", type=Path, default=DEFAULT_PARQUET_DIR, help="Parquet output directory.")
    parser.add_argument("--manifest-output", type=Path, default=DEFAULT_MANIFEST_OUTPUT, help="Manifest JSON output path.")
    parser.add_argument("--query", help="Run a full-text query after building or against an existing index.")
    parser.add_argument(
        "--match-mode",
        choices=["any", "all", "raw"],
        default="any",
        help="Query mode: any=OR/prefix terms, all=AND/prefix terms, raw=SQLite FTS syntax.",
    )
    parser.add_argument("--no-build", action="store_true", help="Skip rebuild and only query the existing index.")
    parser.add_argument("--no-duckdb", action="store_true", help="Skip DuckDB generation.")
    parser.add_argument("--no-parquet", action="store_true", help="Skip Parquet export.")
    parser.add_argument("--limit", type=int, default=10, help="Maximum query rows.")
    args = parser.parse_args(argv)

    root = vault_config.vault_root(args.root)
    output = resolve_path(root, args.output)
    duckdb_output = resolve_path(root, args.duckdb_output)
    parquet_dir = None if args.no_parquet else resolve_path(root, args.parquet_dir)
    manifest_output = resolve_path(root, args.manifest_output)

    if not args.no_build:
        meta = build_index(root, output)
        duckdb_meta = None
        if not args.no_duckdb:
            duckdb_meta = build_duckdb_and_parquet(output, duckdb_output, parquet_dir)
        write_manifest(root, output, meta, duckdb_output if duckdb_meta else None, parquet_dir if duckdb_meta else None, manifest_output)
        print(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True))

    if args.query:
        match_query = build_match_query(args.query, args.match_mode)
        print(f"# MATCH {match_query}")
        for row in run_match_query(output, match_query, args.limit):
            print(
                f"{row['document_id']}\t{row['document_date']}\t{row['document_kind']}\t"
                f"{row['author_authority']}\t{row['registration_number']}\t{row['title']}\t{row['snippet']}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
