#!/usr/bin/env python3
"""Tests for the local Obsidian CLI helpers."""

from __future__ import annotations

import argparse
import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path


import build_court_graph_registry as graph
import obsidian_court_cli as cli


def insert_document(
    con: sqlite3.Connection,
    document_id: str,
    *,
    procedural_role: str = "",
    document_kind: str = "",
) -> None:
    title = document_id
    con.execute(
        "INSERT OR IGNORE INTO graph_nodes(node_id, node_type, label, external_key) VALUES (?, 'document', ?, ?)",
        (document_id, title, document_id),
    )
    con.execute(
        "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            document_id,
            f"wiki/document-snapshots/{document_id}.md",
            title,
            title,
            document_kind,
            procedural_role,
            "",
            "",
            "",
            "2026-07-01",
            "2026-07-01",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "confirmed",
            0,
            title,
            "sha",
        ),
    )


class ObsidianCourtCliTest(unittest.TestCase):
    def test_command_chain_prints_without_crashing_on_missing_status_label(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            db_path = root / "court_graph.sqlite"
            con = sqlite3.connect(db_path)
            try:
                graph.create_schema(con)
                insert_document(
                    con,
                    "DOC-2026-000001",
                    procedural_role="исходящий_документ",
                    document_kind="жалоба",
                )
                con.execute(
                    "INSERT INTO chains VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        "CHAIN-2026-000001",
                        "Тестовая цепочка",
                        "test",
                        "",
                        "",
                        "active",
                        "review",
                    ),
                )
                con.execute(
                    "INSERT INTO chain_members VALUES (?, ?)",
                    ("CHAIN-2026-000001", "DOC-2026-000001"),
                )
                con.commit()
            finally:
                con.close()

            args = argparse.Namespace(
                root=root, db=db_path, chain_id="CHAIN-2026-000001"
            )
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                exit_code = cli.command_chain(args)

        self.assertEqual(exit_code, 0)
        self.assertIn("DOC-2026-000001", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
