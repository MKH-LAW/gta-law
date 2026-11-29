#!/usr/bin/env python3
"""Local CLI for navigating an Obsidian-style vault and its graph registry."""

from __future__ import annotations

import argparse
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import court_dashboard_data as data
import vault_config


TOOLS_DIR = Path(__file__).resolve().parent


def fts_query(text: str) -> str:
    terms = re.findall(r"[\wА-Яа-яЁё-]+", text, flags=re.UNICODE)
    if not terms:
        return ""
    return " OR ".join(f"{term}*" for term in terms[:8])


def print_rows(rows: list[sqlite3.Row], fields: list[str]) -> None:
    for row in rows:
        values = [str(row[field] or "") for field in fields]
        print(" | ".join(values))


def command_search(args: argparse.Namespace) -> int:
    with data.connect(args.db) as con:
        query = fts_query(args.query)
        if query:
            found = con.execute(
                """
                SELECT d.document_id, d.document_kind, d.procedural_role,
                       d.document_date, d.title, d.snapshot_path
                FROM document_fts f
                JOIN documents d ON d.document_id = f.document_id
                WHERE document_fts MATCH ?
                ORDER BY bm25(document_fts)
                LIMIT ?
                """,
                (query, args.limit),
            ).fetchall()
        else:
            found = []
    print_rows(
        found,
        [
            "document_id",
            "document_kind",
            "procedural_role",
            "document_date",
            "title",
            "snapshot_path",
        ],
    )
    return 0


def load_document(con: sqlite3.Connection, document_id: str) -> sqlite3.Row | None:
    return con.execute(
        """
        SELECT document_id, snapshot_path, title, summary, document_kind,
               procedural_role, semantic_role, outcome, next_action,
               document_date, accounting_date, author_authority, target_authority,
               current_status, confidence, needs_review
        FROM documents WHERE document_id = ?
        """,
        (document_id,),
    ).fetchone()


def command_open(args: argparse.Namespace) -> int:
    with data.connect(args.db) as con:
        doc = load_document(con, args.document_id)
    if not doc:
        print(f"Document not found: {args.document_id}", file=sys.stderr)
        return 1
    uri = data.obsidian_uri(vault_config.obsidian_vault_name(args.root), doc["snapshot_path"])
    print(uri)
    if not args.print_only:
        vault_config.open_with_system(uri)
    return 0


def command_doc(args: argparse.Namespace) -> int:
    payload = data.build_dashboard_payload(args.root, args.db)
    enriched_doc = next(
        (
            item
            for item in payload["documents"]
            if item["document_id"] == args.document_id
        ),
        None,
    )
    with data.connect(args.db) as con:
        doc = load_document(con, args.document_id)
        if not doc:
            print(f"Document not found: {args.document_id}", file=sys.stderr)
            return 1
        incoming = con.execute(
            """
            SELECT relation_id, source_node_id, relation_type, confidence, review_status
            FROM relations WHERE target_node_id = ? ORDER BY relation_id
            """,
            (args.document_id,),
        ).fetchall()
        outgoing = con.execute(
            """
            SELECT relation_id, target_node_id, relation_type, confidence, review_status
            FROM relations WHERE source_node_id = ? ORDER BY relation_id
            """,
            (args.document_id,),
        ).fetchall()
        deadlines = con.execute(
            """
            SELECT deadline_id, deadline_status, filing_status, control_date, title
            FROM deadlines WHERE document_ids_json LIKE ? ORDER BY control_date
            """,
            (f"%{args.document_id}%",),
        ).fetchall()
    view = enriched_doc or dict(doc)
    print(
        f"{doc['document_id']} | {view.get('display_date', doc['document_date'])} | {view.get('direction', '')}/{view.get('outcome_tone', doc['current_status'])}"
    )
    print(f"from: {view.get('from_label', doc['author_authority'])}")
    print(f"to: {view.get('to_label', doc['target_authority'])}")
    print(view.get("short_title") or doc["title"])
    print(f"snapshot: {doc['snapshot_path']}")
    print("\nincoming relations:")
    print_rows(
        incoming,
        [
            "relation_id",
            "source_node_id",
            "relation_type",
            "confidence",
            "review_status",
        ],
    )
    print("\noutgoing relations:")
    print_rows(
        outgoing,
        [
            "relation_id",
            "target_node_id",
            "relation_type",
            "confidence",
            "review_status",
        ],
    )
    print("\ndeadlines:")
    print_rows(
        deadlines,
        ["deadline_id", "deadline_status", "filing_status", "control_date", "title"],
    )
    return 0


def command_chain(args: argparse.Namespace) -> int:
    payload = data.build_dashboard_payload(args.root, args.db)
    enriched_chain = next(
        (item for item in payload["chains"] if item["chain_id"] == args.chain_id), None
    )
    enriched_members = [
        item for item in payload["chain_members"] if item["chain_id"] == args.chain_id
    ]
    with data.connect(args.db) as con:
        chain = con.execute(
            "SELECT * FROM chains WHERE chain_id = ?",
            (args.chain_id,),
        ).fetchone()
        if not chain:
            print(f"Chain not found: {args.chain_id}", file=sys.stderr)
            return 1
        members = con.execute(
            """
            SELECT d.document_id, d.document_kind, d.procedural_role,
                   d.document_date, d.title
            FROM chain_members cm
            JOIN documents d ON d.document_id = cm.node_id
            WHERE cm.chain_id = ?
            ORDER BY d.accounting_date, d.document_id
            """,
            (args.chain_id,),
        ).fetchall()
        relations = con.execute(
            """
            SELECT relation_id, source_node_id, relation_type, target_node_id,
                   confidence, review_status
            FROM relations
            WHERE chain_id = ?
            ORDER BY relation_id
            """,
            (args.chain_id,),
        ).fetchall()
        deadlines = con.execute(
            """
            SELECT deadline_id, deadline_status, filing_status, control_date, title
            FROM deadlines WHERE chain_ids_json LIKE ? ORDER BY control_date
            """,
            (f"%{args.chain_id}%",),
        ).fetchall()
    title = (
        enriched_chain.get("display_name") if enriched_chain else chain["chain_subject"]
    )
    print(
        f"{chain['chain_id']} | {title} | {chain['current_status']} | {chain['next_action']}"
    )
    print("\ndocuments:")
    if enriched_members:
        for item in enriched_members:
            print(
                f"{item['document_id']} | {item['display_date']} | {item['from_label']} -> "
                f"{item['to_label']} | {item['short_title']} | {item.get('direction', '')}/{item.get('outcome_tone', '')}"
            )
    else:
        print_rows(
            members,
            [
                "document_id",
                "document_kind",
                "procedural_role",
                "document_date",
                "title",
            ],
        )
    print("\nrelations:")
    print_rows(
        relations,
        [
            "relation_id",
            "source_node_id",
            "relation_type",
            "target_node_id",
            "confidence",
            "review_status",
        ],
    )
    print("\ndeadlines:")
    print_rows(
        deadlines,
        ["deadline_id", "deadline_status", "filing_status", "control_date", "title"],
    )
    return 0


def command_deadlines(args: argparse.Namespace) -> int:
    payload = data.build_dashboard_payload(args.root, args.db)
    selected = payload["deadlines"].get(args.bucket, payload["deadlines"]["all"])
    for item in selected[: args.limit]:
        print(
            f"{item['deadline_id']} | {item['deadline_status']} | {item['filing_status']} | "
            f"{item['control_date']} | {item['title']}"
        )
    return 0


def command_rebuild(args: argparse.Namespace) -> int:
    script = TOOLS_DIR / "build_court_graph_registry.py"
    command = [sys.executable, str(script), "--root", str(args.root)]
    if args.sqlite_only:
        command.extend(["--no-duckdb", "--no-parquet"])
    return subprocess.run(command, cwd=args.root).returncode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Navigate the local vault graph."
    )
    parser.add_argument("--root", type=Path, default=None,
                        help="Vault root. Defaults to $GTA_VAULT_ROOT, then the current directory.")
    parser.add_argument("--db", type=Path, default=data.DEFAULT_GRAPH_DB,
                        help="Graph database (relative to the vault root).")
    sub = parser.add_subparsers(dest="command", required=True)

    search = sub.add_parser(
        "search", help="Search document snapshots through SQLite FTS."
    )
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10)
    search.set_defaults(func=command_search)

    open_doc = sub.add_parser("open", help="Open a document snapshot in Obsidian.")
    open_doc.add_argument("document_id")
    open_doc.add_argument("--print-only", action="store_true")
    open_doc.set_defaults(func=command_open)

    doc = sub.add_parser(
        "doc", help="Show document metadata, relations, and deadlines."
    )
    doc.add_argument("document_id")
    doc.set_defaults(func=command_doc)

    chain = sub.add_parser("chain", help="Show a procedural chain.")
    chain.add_argument("chain_id")
    chain.set_defaults(func=command_chain)

    deadlines = sub.add_parser("deadlines", help="List control points.")
    deadlines.add_argument(
        "--bucket", choices=["all", "overdue", "due_soon", "review"], default="overdue"
    )
    deadlines.add_argument("--limit", type=int, default=25)
    deadlines.set_defaults(func=command_deadlines)

    rebuild = sub.add_parser("rebuild", help="Rebuild the local procedural graph.")
    rebuild.add_argument("--sqlite-only", action="store_true")
    rebuild.set_defaults(func=command_rebuild)
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    args.root = vault_config.vault_root(args.root)
    args.db = args.db if args.db.is_absolute() else args.root / args.db
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
