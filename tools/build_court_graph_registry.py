#!/usr/bin/env python3
"""Build the local typed procedural graph from the vault wiki registries.

Raw court files remain legal evidence. The wiki remains the editable evidence
registry during this migration. This tool compiles that evidence into a local
SQLite graph suitable for graph traversal, audit, FTS, and DuckDB analytics.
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
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

import build_local_court_index as snapshots
import court_control_actions as control_actions
import court_deadline_rules as deadline_rules
import vault_config


SCHEMA_VERSION = "2026-09-22.1"
SNAPSHOT_GLOB = vault_config.SNAPSHOT_GLOB
RELATION_INDEX = vault_config.layout_path("relation_index")
CHAIN_REGISTRY = vault_config.layout_path("chain_registry")
FILE_LOOKUP_INDEX = vault_config.layout_path("file_lookup_index")
FILE_VARIANT_INDEX = vault_config.layout_path("file_variant_index")
DEADLINES = vault_config.layout_path("deadlines")
CONTROL_ACTIONS = vault_config.layout_path("control_actions")
DERIVED = vault_config.derived_dir()
DEFAULT_OUTPUT = DERIVED / "court-graph/sqlite/court_graph.sqlite"
DEFAULT_DUCKDB_OUTPUT = DERIVED / "court-graph/duckdb/court_graph.duckdb"
DEFAULT_PARQUET_DIR = DERIVED / "court-graph/parquet"
DEFAULT_MANIFEST = DERIVED / "court-graph/manifest/latest.json"
EXPORT_TABLES = [
    "meta",
    "graph_nodes",
    "documents",
    "file_variants",
    "chains",
    "chain_members",
    "relations",
    "relation_evidence",
    "deadlines",
    "deadline_assessments",
    "control_actions",
    "control_action_events",
]


def clean_cell(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^`(.*)`$", r"\1", value)
    value = re.sub(r"^\[\[(.*?)\]\]$", r"\1", value)
    return value.strip()


def split_markdown_row(line: str) -> list[str]:
    cells: list[str] = []
    current: list[str] = []
    in_backticks = False
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    for index, char in enumerate(stripped):
        if char == "`" and (index == 0 or stripped[index - 1] != "\\"):
            in_backticks = not in_backticks
        if char == "|" and not in_backticks:
            cells.append("".join(current).strip())
            current = []
            continue
        current.append(char)
    cells.append("".join(current).strip())
    return cells


def parse_file_lookup_index(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    rows: dict[str, dict[str, str]] = {}
    headers: list[str] = []
    required_headers = {"lookup file id", "format", "signature", "source path"}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = split_markdown_row(stripped)
        candidate_headers = [clean_cell(cell).casefold() for cell in cells]
        if required_headers.issubset(set(candidate_headers)):
            headers = candidate_headers
            continue
        if not headers:
            continue
        if all(set(cell.replace(":", "").strip()) <= {"-"} for cell in cells):
            continue
        if len(cells) < len(headers):
            continue
        row = {headers[i]: clean_cell(cells[i]) for i in range(len(headers))}
        variant_id = row.get("lookup file id", "")
        if not re.fullmatch(r"(?:FILE|SEVA-SOURCE|PYPRIMARY-ADDENDUM)-\d{4}-\d{4,6}", variant_id):
            continue
        rows[variant_id] = {
            "document_id": row.get("document id", ""),
            "file_type": row.get("format", ""),
            "signature_status": row.get("signature", ""),
            "source_path": row.get("source path", ""),
            "raw_note": stripped,
        }
    return rows


VARIANT_ID_PATTERN = re.compile(r"(?:FILE|SEVA-SOURCE|PYPRIMARY-ADDENDUM)-\d{4}-\d{4,6}")
DOCUMENT_ID_PATTERN = re.compile(r"DOC-\d{4}-\d{6}")


def variant_index_column(cell: str) -> str:
    """Map one header cell of the file registry to a canonical column key."""
    text = re.sub(r"[^0-9a-zа-яё]+", " ", clean_cell(cell).casefold()).strip()
    if text in {"variant id", "file id"}:
        return "variant_id"
    if text.startswith("document id"):
        return "document_id"
    if text.endswith("path"):
        return "source_path"
    if text.startswith("signature"):
        return "signature_status"
    if text in {"format", "ext"}:
        return "file_type"
    return ""


def parse_file_variant_index(path: Path) -> tuple[dict[str, dict[str, str]], dict[str, int]]:
    """Read the canonical file-variant registry as explicit DOC bindings.

    Dated sections spell their headers differently, so columns are matched by
    normalized names instead of by position. A row only states that a stored
    file belongs to a document that must already exist. It never creates a
    document and never proves legal identity by itself; rows without a DOC id
    stay out of the graph and are reported as a coverage gap instead.
    """
    stats = {"rows": 0, "rows_without_document": 0, "conflicting_rows": 0}
    if not path.exists():
        return {}, stats
    rows: dict[str, dict[str, str]] = {}
    headers: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = split_markdown_row(stripped)
        mapped = [variant_index_column(cell) for cell in cells]
        if {"variant_id", "document_id", "source_path"} <= set(mapped):
            headers = mapped
            continue
        if not headers or len(cells) < len(headers):
            continue
        row = {headers[index]: clean_cell(cells[index])
               for index in range(len(headers)) if headers[index]}
        variant_id = row.get("variant_id", "")
        if not VARIANT_ID_PATTERN.fullmatch(variant_id):
            continue
        stats["rows"] += 1
        document_id = row.get("document_id", "")
        if not DOCUMENT_ID_PATTERN.fullmatch(document_id):
            stats["rows_without_document"] += 1
            continue
        record = {
            "document_id": document_id,
            "file_type": row.get("file_type", ""),
            "signature_status": row.get("signature_status", ""),
            "source_path": row.get("source_path", ""),
            "raw_note": stripped,
        }
        prior = rows.get(variant_id)
        if prior is not None and (prior["document_id"], prior["source_path"]) != (
                record["document_id"], record["source_path"]):
            # Sections are dated and append-only, so a later row corrects an
            # earlier one. The count stays visible as a registry coverage gap.
            stats["conflicting_rows"] += 1
        rows[variant_id] = record
    return rows, stats


def enrich_variant_row(variant: dict[str, str], lookup: dict[str, dict[str, str]]) -> dict[str, str]:
    found = lookup.get(variant["variant_id"])
    if not found:
        return variant
    enriched = dict(variant)
    for key in ("file_type", "signature_status", "source_path", "raw_note"):
        if not enriched.get(key) and found.get(key):
            enriched[key] = found[key]
    return enriched


def source_file_type(source_path: str) -> str:
    suffix = Path(source_path).suffix.lower().lstrip(".")
    return suffix or "file"


def snapshot_source_paths(item: dict[str, Any]) -> list[str]:
    paths: list[str] = []
    for source_path in item.get("source_paths", []):
        if source_path and not source_path.endswith("/") and source_path not in paths:
            paths.append(source_path)
    frontmatter = item.get("frontmatter", {})
    for key in ("primary_source_path", "raw_md_source", "ocr_md"):
        value = str(frontmatter.get(key) or "").strip().strip('"')
        if value.startswith("raw/") and value not in paths:
            paths.append(value)
    return paths


def source_path_variants(document_id: str, item: dict[str, Any], existing: list[dict[str, str]]) -> list[dict[str, str]]:
    used_paths = {str(row.get("source_path") or "") for row in existing}
    rows: list[dict[str, str]] = []
    for source_path in snapshot_source_paths(item):
        if source_path in used_paths:
            continue
        rows.append(
            {
                "variant_id": f"SOURCE-{document_id}-{len(rows) + 1:03d}",
                "document_id": document_id,
                "file_type": source_file_type(source_path),
                "signature_status": "unknown",
                "source_path": source_path,
                "raw_note": f"source path from snapshot: `{source_path}`",
            }
        )
        used_paths.add(source_path)
    return rows


def path_tokens(value: str) -> set[str]:
    normalized = unicodedata.normalize("NFC", value).casefold()
    return {token for token in re.split(r"[^0-9a-zа-яё]+", normalized) if token}


@lru_cache(maxsize=4)
def _source_inventory(filename: str, modified_ns: int, size: int) -> frozenset[str]:
    value = json.loads(Path(filename).read_text(encoding="utf-8"))
    return frozenset(unicodedata.normalize("NFC", item["path"]) for item in value["files"]
        if not Path(item["path"]).is_absolute() and ".." not in Path(item["path"]).parts)


def remote_source_paths(root: Path) -> frozenset[str]:
    # Optional: originals may be stored on another machine. Absence from the
    # local filesystem is then not evidence that their registered paths
    # should become Markdown paths. The inventory lists known original paths.
    inventory = vault_config.source_inventory_path(root)
    if not inventory.is_file():
        return frozenset()
    stat = inventory.stat()
    return _source_inventory(str(inventory), stat.st_mtime_ns, stat.st_size)


def existing_workspace_file(root: Path, source_path: str) -> bool:
    local = vault_config.resolve_source_path(root, source_path)
    if local is None:
        return False
    return local.is_file() or unicodedata.normalize("NFC", source_path) in remote_source_paths(root)


def build_basename_index(root: Path) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for source_path in sorted(remote_source_paths(root)):
        index.setdefault(unicodedata.normalize("NFC", Path(source_path).name), []).append(source_path)
    for prefix, base in vault_config.source_search_dirs(root):
        if not base.exists():
            continue
        for dirpath, _dirnames, filenames in os.walk(base, followlinks=True):
            for filename in filenames:
                path = Path(dirpath) / filename
                try:
                    rel_path = (Path(prefix) / path.relative_to(base)).as_posix()
                except ValueError:
                    continue
                matches = index.setdefault(unicodedata.normalize("NFC", filename), [])
                if rel_path not in matches:
                    matches.append(rel_path)
    return index


def best_basename_match(source_path: str, matches: list[str]) -> str:
    if not matches:
        return source_path
    if len(matches) == 1:
        return matches[0]
    original_tokens = path_tokens(source_path)
    scored = sorted(
        ((len(original_tokens & path_tokens(match)), match) for match in matches),
        reverse=True,
    )
    if len(scored) >= 2 and scored[0][0] > scored[1][0] and scored[0][0] > 0:
        return scored[0][1]
    return source_path


def repair_source_path(root: Path, source_path: str, basename_index: dict[str, list[str]]) -> str:
    if not source_path or existing_workspace_file(root, source_path):
        return source_path
    candidate = Path(source_path)
    if ".." in candidate.parts:
        return source_path
    repaired = best_basename_match(source_path, basename_index.get(unicodedata.normalize("NFC", candidate.name), []))
    if repaired != source_path:
        return repaired
    if candidate.suffix.casefold() == ".pdf":
        markdown_name = unicodedata.normalize("NFC", candidate.with_suffix(".md").name)
        return best_basename_match(source_path, basename_index.get(markdown_name, []))
    return repaired


def node_id_for(value: str) -> tuple[str, str, str]:
    """Return stable node id, type, and readable label for an index endpoint."""
    value = clean_cell(value)
    document = re.search(r"DOC-\d{4}-\d{6}", value)
    if document:
        return document.group(0), "document", document.group(0)
    chain = re.fullmatch(r"CHAIN-\d{4}-\d{6}", value)
    if chain:
        return chain.group(0), "procedural_chain", chain.group(0)
    if "ИП" in value or re.search(r"\d{3,}/\d{2}/\d{5,}(?:-ИП)?", value):
        node_type = "enforcement_proceeding"
    elif re.search(r"(?:\d+[аa]?[-–]\d+|Ма[-–]|М[-–])", value, flags=re.IGNORECASE):
        node_type = "court_case"
    else:
        node_type = "external_reference"
    digest = hashlib.sha256(value.casefold().encode("utf-8")).hexdigest()[:16]
    return f"EXT-{digest}", node_type, value


def parse_relationship_index(path: Path) -> list[dict[str, str]]:
    """Parse V3 Markdown tables and reject conflicting reuse of a REL id."""
    if not path.exists():
        return []

    logical: dict[str, dict[str, str]] = {}
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.startswith("| `REL-"):
            continue
        cells = [clean_cell(cell) for cell in line.strip().strip("|").split("|")]
        if len(cells) != 9:
            continue
        relation_id = re.search(r"REL-\d{4}-\d{6}", cells[0])
        if not relation_id:
            continue
        row = {
            "relation_id": relation_id.group(0),
            "relation_type": cells[1],
            "source": cells[2],
            "target": cells[3],
            "chain_id": "" if cells[4] in {"", "_none", "none", "not_applicable"} else cells[4],
            "anchor": cells[5],
            "confidence": cells[6],
            "status": cells[7],
            "note": cells[8],
            "source_line": str(line_number),
        }
        prior = logical.get(row["relation_id"])
        if prior:
            comparable = ("relation_type", "source", "target", "chain_id", "anchor", "confidence", "status")
            if any(prior[key] != row[key] for key in comparable):
                raise ValueError(f"conflicting definitions for {row['relation_id']} in {path}")
            continue
        logical[row["relation_id"]] = row
    return list(logical.values())


def parse_chain_registry(path: Path) -> dict[str, dict[str, Any]]:
    """Read structured YAML blocks and tabular addenda from the chain registry."""
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    records: dict[str, dict[str, Any]] = {}
    pattern = re.compile(r"^###\s+(CHAIN-\d{4}-\d{6}).*?^```yaml\n(.*?)^```", re.MULTILINE | re.DOTALL)
    for match in pattern.finditer(text):
        chain_id, block = match.groups()
        values: dict[str, Any] = {"chain_id": chain_id, "documents": []}
        current_list: str | None = None
        for line in block.splitlines():
            list_item = re.match(r"^\s*-\s+(.*)$", line)
            if list_item and current_list:
                values.setdefault(current_list, []).append(clean_cell(list_item.group(1)))
                continue
            key_value = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
            if not key_value:
                continue
            key, value = key_value.groups()
            if not value:
                values[key] = []
                current_list = key
            else:
                values[key] = clean_cell(value).strip('"')
                current_list = None
        prior = records.get(chain_id, {"chain_id": chain_id, "documents": []})
        merged = dict(prior)
        for key, value in values.items():
            if key in {"documents", "added_documents"}:
                documents = list(merged.get("documents", []))
                for document_id in value if isinstance(value, list) else []:
                    if document_id not in documents:
                        documents.append(document_id)
                merged["documents"] = documents
            elif value != "" and value != []:
                merged[key] = value
        records[chain_id] = merged

    headers: list[str] = []
    required_headers = {"chain id", "subject", "category", "anchor document"}
    header_aliases = {
        "type": "category",
        "anchor": "anchor document",
        "number": "anchor number",
        "documents": "member documents",
    }
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = split_markdown_row(stripped)
        candidate_headers = [header_aliases.get(clean_cell(cell).casefold(), clean_cell(cell).casefold()) for cell in cells]
        if required_headers.issubset(set(candidate_headers)):
            headers = candidate_headers
            continue
        if not headers or all(set(cell.replace(":", "").strip()) <= {"-"} for cell in cells):
            continue
        if len(cells) < len(headers):
            continue
        row = {headers[index]: clean_cell(cells[index]) for index in range(len(headers))}
        chain_id = row.get("chain id", "")
        if not re.fullmatch(r"CHAIN-\d{4}-\d{6}", chain_id):
            continue
        prior = records.get(chain_id, {"chain_id": chain_id, "documents": []})
        documents = list(prior.get("documents", []))
        anchor_document = row.get("anchor document", prior.get("anchor_document", "")) or prior.get("anchor_document", "")
        if re.fullmatch(r"DOC-\d{4}-\d{6}", anchor_document) and anchor_document not in documents:
            documents.append(anchor_document)
        for document_id in re.findall(r"DOC-\d{4}-\d{6}", row.get("member documents", "")):
            if document_id not in documents:
                documents.append(document_id)
        records[chain_id] = {
            **prior,
            "chain_id": chain_id,
            "chain_subject": row.get("subject", prior.get("chain_subject", "")) or prior.get("chain_subject", ""),
            "chain_type": row.get("category", prior.get("chain_type", "")) or prior.get("chain_type", ""),
            "anchor_document": anchor_document,
            "anchor_number": row.get("anchor number", prior.get("anchor_number", "")) or prior.get("anchor_number", ""),
            "current_status": row.get("status", prior.get("current_status", "")) or prior.get("current_status", ""),
            "next_action": row.get("next action", prior.get("next_action", "")) or prior.get("next_action", ""),
            "documents": documents,
        }
    return records


def read_deadlines(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSONL deadline at {path}:{line_number}") from exc
        deadline_id = str(row.get("deadline_id") or "").strip()
        if not deadline_id:
            raise ValueError(f"missing deadline_id at {path}:{line_number}")
        if deadline_id in seen:
            raise ValueError(f"duplicate deadline_id {deadline_id} in {path}")
        if row.get("filing_status") not in {"confirmed", "presumed", "not_applicable", "unknown"}:
            raise ValueError(f"invalid filing_status for {deadline_id}")
        seen.add(deadline_id)
        records.append(row)
    return records


def create_schema(con: sqlite3.Connection) -> None:
    con.executescript(
        """
        PRAGMA foreign_keys = ON;

        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

        CREATE TABLE graph_nodes (
            node_id TEXT PRIMARY KEY,
            node_type TEXT NOT NULL,
            label TEXT NOT NULL,
            external_key TEXT
        );

        CREATE TABLE documents (
            document_id TEXT PRIMARY KEY REFERENCES graph_nodes(node_id),
            snapshot_path TEXT NOT NULL,
            title TEXT NOT NULL,
            summary TEXT NOT NULL,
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
            full_text TEXT NOT NULL,
            body_sha256 TEXT NOT NULL
        );

        CREATE TABLE file_variants (
            variant_id TEXT NOT NULL,
            document_id TEXT NOT NULL REFERENCES documents(document_id),
            file_type TEXT,
            signature_status TEXT,
            source_path TEXT,
            raw_note TEXT,
            PRIMARY KEY (variant_id, document_id)
        );

        CREATE TABLE chains (
            chain_id TEXT PRIMARY KEY,
            chain_subject TEXT,
            chain_type TEXT,
            anchor_document_id TEXT,
            anchor_number TEXT,
            current_status TEXT,
            next_action TEXT
        );

        CREATE TABLE chain_members (
            chain_id TEXT NOT NULL REFERENCES chains(chain_id),
            node_id TEXT NOT NULL REFERENCES graph_nodes(node_id),
            PRIMARY KEY (chain_id, node_id)
        );

        CREATE TABLE relations (
            relation_id TEXT PRIMARY KEY,
            source_node_id TEXT NOT NULL REFERENCES graph_nodes(node_id),
            target_node_id TEXT NOT NULL REFERENCES graph_nodes(node_id),
            relation_type TEXT NOT NULL,
            chain_id TEXT REFERENCES chains(chain_id),
            anchor TEXT,
            confidence TEXT NOT NULL,
            review_status TEXT NOT NULL,
            source_note TEXT NOT NULL,
            source_path TEXT NOT NULL,
            source_line INTEGER NOT NULL
        );

        CREATE TABLE relation_evidence (
            relation_id TEXT PRIMARY KEY REFERENCES relations(relation_id),
            evidence_text TEXT NOT NULL,
            origin_path TEXT NOT NULL,
            origin_line INTEGER NOT NULL
        );

        CREATE TABLE deadlines (
            deadline_id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            document_ids_json TEXT NOT NULL,
            chain_ids_json TEXT NOT NULL,
            deadline_type TEXT NOT NULL,
            deadline_status TEXT NOT NULL,
            filing_status TEXT NOT NULL,
            filing_date TEXT,
            filing_channel TEXT,
            control_date TEXT NOT NULL,
            escalation_date TEXT,
            target_authority TEXT,
            legal_basis TEXT,
            next_action TEXT,
            calendar_sync_status TEXT NOT NULL,
            calendar_event_id TEXT,
            needs_review INTEGER NOT NULL,
            source_path TEXT NOT NULL
        );

        CREATE TABLE deadline_assessments (
            deadline_id TEXT PRIMARY KEY REFERENCES deadlines(deadline_id),
            assessment_json TEXT NOT NULL
        );

        CREATE TABLE control_actions (
            action_id TEXT PRIMARY KEY,
            track_type TEXT NOT NULL,
            track_id TEXT NOT NULL,
            stage_id TEXT NOT NULL,
            parent_stage_id TEXT,
            action_type TEXT NOT NULL,
            state TEXT NOT NULL,
            title TEXT NOT NULL,
            basis_document_ids_json TEXT NOT NULL,
            chain_ids_json TEXT NOT NULL,
            deadline_ids_json TEXT NOT NULL,
            supporting_document_id TEXT,
            candidate_document_id TEXT,
            due_date TEXT,
            due_date_source TEXT,
            route_from TEXT,
            route_to TEXT,
            court_name TEXT,
            case_number TEXT,
            procedural_instance TEXT,
            needs_review INTEGER NOT NULL,
            updated_at TEXT NOT NULL,
            source_event_id TEXT
        );

        CREATE TABLE control_action_events (
            event_id TEXT PRIMARY KEY,
            action_id TEXT NOT NULL REFERENCES control_actions(action_id),
            event_type TEXT NOT NULL,
            recorded_at TEXT NOT NULL,
            recorded_by TEXT NOT NULL,
            event_json TEXT NOT NULL,
            source_path TEXT NOT NULL,
            source_line INTEGER NOT NULL
        );

        CREATE VIRTUAL TABLE document_fts USING fts5(
            document_id UNINDEXED,
            title,
            summary,
            full_text,
            tokenize = 'unicode61 remove_diacritics 2'
        );
        """
    )


def add_node(con: sqlite3.Connection, node_id: str, node_type: str, label: str, external_key: str = "") -> None:
    con.execute(
        "INSERT OR IGNORE INTO graph_nodes(node_id, node_type, label, external_key) VALUES (?, ?, ?, ?)",
        (node_id, node_type, label, external_key),
    )


def validate_control_action_references(
    actions: dict[str, dict[str, Any]],
    document_ids: set[str],
    deadline_ids: set[str],
    chain_ids: set[str],
) -> None:
    for action in actions.values():
        for document_id in list(action.get("basis_document_ids") or []):
            if document_id not in document_ids:
                raise ValueError(f"unknown document {document_id} in {action['action_id']}")
        for key in ("supporting_document_id", "candidate_document_id"):
            document_id = str(action.get(key) or "")
            if document_id and document_id not in document_ids:
                raise ValueError(f"unknown document {document_id} in {action['action_id']}")
        for deadline_id in list(action.get("deadline_ids") or []):
            if deadline_id not in deadline_ids:
                raise ValueError(f"unknown deadline {deadline_id} in {action['action_id']}")
        for chain_id in list(action.get("chain_ids") or []):
            if chain_id not in chain_ids:
                raise ValueError(f"unknown chain {chain_id} in {action['action_id']}")


def insert_control_actions(
    con: sqlite3.Connection,
    actions: dict[str, dict[str, Any]],
    events: list[dict[str, Any]],
) -> None:
    for action in sorted(actions.values(), key=lambda row: row["action_id"]):
        con.execute(
            """
            INSERT INTO control_actions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                action["action_id"],
                str(action.get("track_type") or "unclassified"),
                str(action.get("track_id") or ""),
                str(action.get("stage_id") or ""),
                str(action.get("parent_stage_id") or ""),
                str(action.get("action_type") or "control_deadline"),
                str(action.get("state") or "needs_review"),
                str(action.get("title") or action["action_id"]),
                json.dumps(action.get("basis_document_ids") or [], ensure_ascii=False),
                json.dumps(action.get("chain_ids") or [], ensure_ascii=False),
                json.dumps(action.get("deadline_ids") or [], ensure_ascii=False),
                str(action.get("supporting_document_id") or ""),
                str(action.get("candidate_document_id") or ""),
                str(action.get("due_date") or ""),
                str(action.get("due_date_source") or ""),
                str(action.get("route_from") or ""),
                str(action.get("route_to") or ""),
                str(action.get("court_name") or ""),
                str(action.get("case_number") or ""),
                str(action.get("procedural_instance") or ""),
                int(bool(action.get("needs_review", False))),
                str(action.get("updated_at") or ""),
                str(action.get("source_event_id") or ""),
            ),
        )
    for event in events:
        con.execute(
            """
            INSERT INTO control_action_events VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event["event_id"],
                event["action_id"],
                event["event_type"],
                event["recorded_at"],
                event["recorded_by"],
                json.dumps(
                    {key: value for key, value in event.items() if not key.startswith("_")},
                    ensure_ascii=False,
                    sort_keys=True,
                ),
                str(event.get("_source_path") or CONTROL_ACTIONS.as_posix()),
                int(event.get("_source_line") or 0),
            ),
        )


def build_graph(root: Path, output: Path, control_actions_path: Path | None = None) -> dict[str, str]:
    root = root.resolve()
    snapshot_paths = sorted(root.glob(SNAPSHOT_GLOB))
    # A freshly initialised vault has no snapshots yet: build an empty graph.

    relations = parse_relationship_index(root / RELATION_INDEX)
    file_lookup = parse_file_lookup_index(root / FILE_LOOKUP_INDEX)
    variant_index, variant_index_stats = parse_file_variant_index(root / FILE_VARIANT_INDEX)
    # Explicit lookup rows win where both registries describe one FILE id.
    file_registry = {**variant_index, **file_lookup}
    basename_index = build_basename_index(root)
    chains = parse_chain_registry(root / CHAIN_REGISTRY)
    deadlines = read_deadlines(root / DEADLINES)
    event_path = control_actions_path if control_actions_path else root / CONTROL_ACTIONS
    events = control_actions.read_events(event_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=output.name, suffix=".tmp", dir=output.parent)
    os.close(fd)
    temporary = Path(temp_name)

    con = sqlite3.connect(temporary)
    try:
        create_schema(con)
        document_count = variant_count = chain_member_count = 0
        snapshot_relation_ids: set[str] = set()

        deadline_documents = []
        for snapshot_path in snapshot_paths:
            item = snapshots.read_snapshot(snapshot_path, root)
            frontmatter = item["frontmatter"]
            document_id = item["document_id"]
            deadline_documents.append({**frontmatter, 'document_id':document_id,
                'title':item['title'], 'snapshot_path':item['snapshot_path']})
            add_node(con, document_id, "document", document_id, document_id)
            row = {field: str(frontmatter.get(field) or "") for field in snapshots.TEXT_FIELDS}
            con.execute(
                """
                INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    item["snapshot_path"],
                    item["title"],
                    item["summary"],
                    row["document_kind"], row["procedural_role"], row["semantic_role"], row["outcome"], row["next_action"],
                    row["document_date"], row["accounting_date"], row["author_person"], row["author_authority"],
                    row["target_authority"], row["target_addressee"], row["target_person"], row["submission_number"],
                    row["registration_number"], row["related_enforcement_number"], row["current_status"], row["confidence"],
                    snapshots.bool_to_int(frontmatter.get("needs_review")), item["full_text"], item["sha256"],
                ),
            )
            con.execute(
                "INSERT INTO document_fts(document_id, title, summary, full_text) VALUES (?, ?, ?, ?)",
                (document_id, item["title"], item["summary"], item["full_text"]),
            )
            document_count += 1
            variant_rows = list(item["variant_rows"])
            variant_rows.extend(source_path_variants(document_id, item, variant_rows))
            for variant in variant_rows:
                variant = enrich_variant_row(variant, file_registry)
                variant["source_path"] = repair_source_path(root, variant["source_path"], basename_index)
                if variant["source_path"]:
                    variant["file_type"] = source_file_type(variant["source_path"])
                con.execute(
                    "INSERT OR REPLACE INTO file_variants VALUES (?, ?, ?, ?, ?, ?)",
                    (variant["variant_id"], document_id, variant["file_type"], variant["signature_status"], variant["source_path"], variant["raw_note"]),
                )
                variant_count += 1
            for relation_id in snapshots.as_list(frontmatter.get("relationship_ids")):
                snapshot_relation_ids.add(relation_id)

        # The canonical file registry can know variants not yet repeated in a
        # document's Markdown table. Project explicit, existing DOC bindings;
        # never infer a new legal identity for _unmapped or missing cards.
        projected_variants = 0
        for variant_id, variant in file_registry.items():
            document_id = variant.get("document_id", "")
            if not re.fullmatch(r"DOC-\d{4}-\d{6}", document_id):
                continue
            if not con.execute("SELECT 1 FROM documents WHERE document_id=?", (document_id,)).fetchone():
                continue
            if con.execute("SELECT 1 FROM file_variants WHERE variant_id=?", (variant_id,)).fetchone():
                continue
            source_path = repair_source_path(root, variant["source_path"], basename_index)
            con.execute("INSERT INTO file_variants VALUES (?, ?, ?, ?, ?, ?)",
                (variant_id, document_id, source_file_type(source_path),
                 variant["signature_status"], source_path, variant["raw_note"]))
            variant_count += 1
            projected_variants += 1

        chain_ids = set(chains)
        for snapshot_path in snapshot_paths:
            frontmatter, _ = snapshots.parse_frontmatter(snapshot_path.read_text(encoding="utf-8"))
            chain_ids.update(snapshots.as_list(frontmatter.get("chain_ids")))
        for chain_id in sorted(chain_ids):
            record = chains.get(chain_id, {})
            con.execute(
                "INSERT INTO chains VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    chain_id,
                    str(record.get("chain_subject") or ""),
                    str(record.get("chain_type") or ""),
                    str(record.get("anchor_document") or ""),
                    str(record.get("anchor_number") or ""),
                    str(record.get("current_status") or ""),
                    str(record.get("next_action") or ""),
                ),
            )
            add_node(con, chain_id, "procedural_chain", chain_id, chain_id)
            for document_id in record.get("documents", []):
                if re.fullmatch(r"DOC-\d{4}-\d{6}", document_id):
                    add_node(con, document_id, "document", document_id, document_id)
                    con.execute("INSERT OR IGNORE INTO chain_members VALUES (?, ?)", (chain_id, document_id))
                    chain_member_count += 1

        for snapshot_path in snapshot_paths:
            frontmatter, _ = snapshots.parse_frontmatter(snapshot_path.read_text(encoding="utf-8"))
            document_id = str(frontmatter.get("document_id") or snapshot_path.stem)
            for chain_id in snapshots.as_list(frontmatter.get("chain_ids")):
                con.execute("INSERT OR IGNORE INTO chain_members VALUES (?, ?)", (chain_id, document_id))
                chain_member_count += 1

        for relation in relations:
            source_id, source_type, source_label = node_id_for(relation["source"])
            target_id, target_type, target_label = node_id_for(relation["target"])
            add_node(con, source_id, source_type, source_label, relation["source"])
            add_node(con, target_id, target_type, target_label, relation["target"])
            if relation["chain_id"] and relation["chain_id"] not in chain_ids:
                con.execute("INSERT INTO chains VALUES (?, '', '', '', '', '', '')", (relation["chain_id"],))
                add_node(con, relation["chain_id"], "procedural_chain", relation["chain_id"], relation["chain_id"])
                chain_ids.add(relation["chain_id"])
            con.execute(
                "INSERT INTO relations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    relation["relation_id"], source_id, target_id, relation["relation_type"], relation["chain_id"] or None,
                    relation["anchor"], relation["confidence"], relation["status"], relation["note"],
                    RELATION_INDEX.as_posix(), int(relation["source_line"]),
                ),
            )
            con.execute(
                "INSERT INTO relation_evidence VALUES (?, ?, ?, ?)",
                (relation["relation_id"], relation["note"], RELATION_INDEX.as_posix(), int(relation["source_line"])),
            )

        deadlines, assessments = deadline_rules.compile_controls(
            deadlines, deadline_documents, relations, deadline_rules.read_policy(root), events)
        for deadline in deadlines:
            con.execute(
                """
                INSERT INTO deadlines VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    deadline["deadline_id"], str(deadline.get("title") or deadline["deadline_id"]),
                    json.dumps(deadline.get("document_ids", []), ensure_ascii=False),
                    json.dumps(deadline.get("chain_ids", []), ensure_ascii=False),
                    str(deadline.get("deadline_type") or "ручной_контроль"),
                    str(deadline.get("deadline_status") or "planned"), str(deadline["filing_status"]),
                    str(deadline.get("filing_date") or ""), str(deadline.get("filing_channel") or ""),
                    str(deadline.get("control_date") or ""), str(deadline.get("escalation_date") or ""),
                    str(deadline.get("target_authority") or ""), str(deadline.get("legal_basis") or ""),
                    str(deadline.get("next_action") or ""), str(deadline.get("calendar_sync_status") or "pending"),
                    str(deadline.get("calendar_event_id") or ""), int(bool(deadline.get("needs_review", False))),
                    str(deadline.get('source_path') or DEADLINES.as_posix()),
                ),
            )

        for deadline_id, assessment in assessments.items():
            con.execute('INSERT INTO deadline_assessments VALUES (?, ?)',
                (deadline_id, json.dumps(assessment,ensure_ascii=False)))

        default_actions = [control_actions.default_action(deadline) for deadline in deadlines]
        folded_actions = control_actions.fold_events(events, default_actions)
        validate_control_action_references(
            folded_actions,
            {row[0] for row in con.execute("SELECT document_id FROM documents")},
            {row[0] for row in con.execute("SELECT deadline_id FROM deadlines")},
            {row[0] for row in con.execute("SELECT chain_id FROM chains")},
        )
        insert_control_actions(con, folded_actions, events)

        relation_ids = {relation["relation_id"] for relation in relations}
        meta = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "documents": str(document_count),
            "file_variants": str(variant_count),
            "file_variants_projected_from_registry": str(projected_variants),
            "file_variant_index_rows": str(variant_index_stats["rows"]),
            "file_variant_index_rows_without_document": str(variant_index_stats["rows_without_document"]),
            "file_variant_index_conflicting_rows": str(variant_index_stats["conflicting_rows"]),
            "chains": str(len(chain_ids)),
            "chain_members": str(con.execute("SELECT COUNT(*) FROM chain_members").fetchone()[0]),
            "relations": str(len(relations)),
            "deadlines": str(len(deadlines)),
            "automatic_deadlines": str(sum(a['origin']=='automatic' for a in assessments.values())),
            "deadline_rule_version": deadline_rules.VERSION if assessments else 'disabled',
            "control_actions": str(len(folded_actions)),
            "control_action_events": str(len(events)),
            "snapshot_relation_ids_missing_from_index": str(len(snapshot_relation_ids - relation_ids)),
            "index_relation_ids_not_referenced_by_snapshots": str(len(relation_ids - snapshot_relation_ids)),
        }
        con.executemany("INSERT INTO meta(key, value) VALUES (?, ?)", meta.items())
        con.commit()
        con.close()
        temporary.replace(output)
        return meta
    except Exception:
        con.close()
        temporary.unlink(missing_ok=True)
        raise


def sqlite_columns(con: sqlite3.Connection, table: str) -> list[tuple[str, str]]:
    return [(row[1], row[2] or "TEXT") for row in con.execute(f"PRAGMA table_info({table})")]


def duckdb_type(sqlite_type: str) -> str:
    return "BIGINT" if "INT" in sqlite_type.upper() else "VARCHAR"


def quote_ident(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def export_duckdb(sqlite_output: Path, duckdb_output: Path, parquet_dir: Path | None) -> None:
    try:
        import duckdb
    except ImportError as exc:
        raise RuntimeError(
            "DuckDB is optional and is not installed. Run with: "
            "uv run --with duckdb python tools/build_court_graph_registry.py --root <vault>"
        ) from exc

    duckdb_output.parent.mkdir(parents=True, exist_ok=True)
    if parquet_dir:
        parquet_dir.mkdir(parents=True, exist_ok=True)
    sqlite_con = sqlite3.connect(sqlite_output)
    duck_con = duckdb.connect(duckdb_output.as_posix())
    try:
        for table in EXPORT_TABLES:
            columns = sqlite_columns(sqlite_con, table)
            defs = ", ".join(f"{quote_ident(name)} {duckdb_type(kind)}" for name, kind in columns)
            duck_con.execute(f"DROP TABLE IF EXISTS {quote_ident(table)}")
            duck_con.execute(f"CREATE TABLE {quote_ident(table)} ({defs})")
            names = [name for name, _ in columns]
            rows = sqlite_con.execute(f"SELECT {', '.join(quote_ident(name) for name in names)} FROM {quote_ident(table)}").fetchall()
            if rows:
                duck_con.executemany(
                    f"INSERT INTO {quote_ident(table)} VALUES ({', '.join(['?'] * len(names))})",
                    rows,
                )
            if parquet_dir:
                duck_con.execute(
                    f"COPY {quote_ident(table)} TO ? (FORMAT PARQUET, COMPRESSION ZSTD)",
                    [(parquet_dir / f"{table}.parquet").as_posix()],
                )
    finally:
        duck_con.close()
        sqlite_con.close()


def write_manifest(
    root: Path,
    output: Path,
    meta: dict[str, str],
    manifest: Path,
    duckdb_output: Path | None,
    parquet_dir: Path | None,
) -> None:
    manifest.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": meta["generated_at"],
        "canonical_inputs": [
            SNAPSHOT_GLOB,
            RELATION_INDEX.as_posix(),
            CHAIN_REGISTRY.as_posix(),
            FILE_VARIANT_INDEX.as_posix(),
            DEADLINES.as_posix(),
            CONTROL_ACTIONS.as_posix(),
            deadline_rules.POLICY_PATH.as_posix(),
        ],
        "derived_sqlite": output.relative_to(root).as_posix(),
        "derived_duckdb": duckdb_output.relative_to(root).as_posix() if duckdb_output else None,
        "derived_parquet": parquet_dir.relative_to(root).as_posix() if parquet_dir else None,
        "deadline_rule_version": meta.get('deadline_rule_version', 'disabled'),
        "counts": {key: int(value) for key, value in meta.items() if key not in {"schema_version", "generated_at", "deadline_rule_version"}},
    }
    manifest.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build the local procedural graph registry for a vault.")
    parser.add_argument("--root", type=Path, default=None,
                        help="Vault root. Defaults to $GTA_VAULT_ROOT, then the current directory.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--duckdb-output", type=Path, default=DEFAULT_DUCKDB_OUTPUT)
    parser.add_argument("--parquet-dir", type=Path, default=DEFAULT_PARQUET_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--no-duckdb", action="store_true")
    parser.add_argument("--no-parquet", action="store_true")
    args = parser.parse_args(argv)
    root = vault_config.vault_root(args.root)
    output = args.output if args.output.is_absolute() else root / args.output
    duckdb_output = args.duckdb_output if args.duckdb_output.is_absolute() else root / args.duckdb_output
    parquet_dir = None if args.no_parquet else (args.parquet_dir if args.parquet_dir.is_absolute() else root / args.parquet_dir)
    manifest = args.manifest if args.manifest.is_absolute() else root / args.manifest
    meta = build_graph(root, output)
    if not args.no_duckdb:
        export_duckdb(output, duckdb_output, parquet_dir)
    write_manifest(root, output, meta, manifest, None if args.no_duckdb else duckdb_output, None if args.no_duckdb else parquet_dir)
    print(json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
