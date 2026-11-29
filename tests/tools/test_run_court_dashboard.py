#!/usr/bin/env python3
"""Tests for the local dashboard server helpers."""

from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path


import build_court_graph_registry as graph
import run_court_dashboard as server
from test_court_dashboard_tools import insert_document


class ResolveSourcePdfTest(unittest.TestCase):
    def test_dashboard_html_has_operational_queue_views(self) -> None:
        self.assertIn('data-tab="actions"', server.HTML)
        self.assertIn("Требует действия", server.HTML)
        self.assertIn("Ожидаем ответа", server.HTML)
        self.assertIn("На проверке", server.HTML)
        self.assertIn("Завершено", server.HTML)
        self.assertIn("/api/open-source?doc=", server.HTML)
        self.assertIn("<dialog", server.HTML)

    def test_dashboard_html_uses_clear_date_status_and_filter_labels(self) -> None:
        self.assertIn("Дата документа", server.HTML)
        self.assertIn("Контрольная дата", server.HTML)
        self.assertIn("ФИО / участник", server.HTML)
        self.assertIn("Орган / суд / ФССП", server.HTML)
        self.assertIn("process_status_label", server.HTML)
        self.assertIn("status-chip", server.HTML)
        self.assertNotIn('<label for="surname">Фамилия</label>', server.HTML)

    def test_dashboard_html_explains_waiting_deadlines_and_chain_timeline(self) -> None:
        self.assertIn("Ожидаем до", server.HTML)
        self.assertIn("Подтверждающие документы не привязаны", server.HTML)
        self.assertNotIn("доказательства не выбраны", server.HTML)
        self.assertIn("chain-timeline", server.HTML)
        self.assertIn("Лента цепочки", server.HTML)
        self.assertIn("Ближайший срок", server.HTML)

    def test_dashboard_html_exposes_evidence_backed_decisions(self) -> None:
        self.assertIn('data-event-type="response_confirmed"', server.HTML)
        self.assertIn('data-event-type="candidate_rejected"', server.HTML)
        self.assertIn('data-event-type="completed"', server.HTML)
        self.assertIn("data-open-doc=", server.HTML)
        self.assertIn("data-open-note=", server.HTML)

    def test_document_click_does_not_fallback_to_obsidian_note(self) -> None:
        self.assertIn("Исходный файл не найден для этого документа", server.HTML)
        self.assertNotIn("fall through to the Obsidian note", server.HTML)
        self.assertNotIn("await openNote(documentId);", server.HTML)

    def test_resolves_existing_pdf_referenced_by_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "raw" / "court-documents").mkdir(parents=True)
            pdf_path = root / "raw" / "court-documents" / "file.pdf"
            pdf_path.write_bytes(b"%PDF-1.4")
            (root / "wiki" / "document-snapshots").mkdir(parents=True)
            snapshot = root / "wiki" / "document-snapshots" / "DOC-2026-000001.md"
            snapshot.write_text(
                "- primary_source_path: `raw/court-documents/file.pdf`\n",
                encoding="utf-8",
            )

            resolved = server.resolve_source_pdf(
                root, "wiki/document-snapshots/DOC-2026-000001.md"
            )

        self.assertEqual(resolved, pdf_path.resolve())

    def test_returns_none_when_snapshot_has_no_source_path(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "wiki" / "document-snapshots").mkdir(parents=True)
            snapshot = root / "wiki" / "document-snapshots" / "DOC-2026-000002.md"
            snapshot.write_text("# just a note\n", encoding="utf-8")

            resolved = server.resolve_source_pdf(
                root, "wiki/document-snapshots/DOC-2026-000002.md"
            )

        self.assertIsNone(resolved)

    def test_resolve_source_file_prefers_pdf_variant(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            db_path = root / "court_graph.sqlite"
            (root / "raw").mkdir()
            txt_path = root / "raw" / "doc.txt"
            pdf_path = root / "raw" / "doc.pdf"
            txt_path.write_text("text", encoding="utf-8")
            pdf_path.write_bytes(b"%PDF-1.4")
            con = sqlite3.connect(db_path)
            con.row_factory = sqlite3.Row
            try:
                graph.create_schema(con)
                insert_document(con, "DOC-2026-000001")
                con.execute(
                    "INSERT INTO file_variants VALUES (?, ?, ?, ?, ?, ?)",
                    ("VAR-2", "DOC-2026-000001", "txt", "", "raw/doc.txt", ""),
                )
                con.execute(
                    "INSERT INTO file_variants VALUES (?, ?, ?, ?, ?, ?)",
                    ("VAR-1", "DOC-2026-000001", "pdf", "", "raw/doc.pdf", ""),
                )
                con.commit()
                resolved = server.resolve_source_file(root, con, "DOC-2026-000001")
            finally:
                con.close()

        self.assertEqual(resolved, pdf_path.resolve())

    def test_resolve_source_file_uses_lookup_enriched_graph_variant(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            (snapshots / "DOC-2026-999999.md").write_text(
                """---
document_id: DOC-2026-999999
snapshot_status: confirmed
document_kind: ответ
procedural_role: входящий_ответ
semantic_role: substantive_response
document_date: 2026-07-29
accounting_date: 2026-07-29
confidence: confirmed
needs_review: false
chain_ids: []
variant_ids: ["FILE-2026-999999"]
relationship_ids: []
---

# DOC-2026-999999

Ответ.
""",
                encoding="utf-8",
            )
            (root / "wiki" / "file-lookup-index.md").write_text(
                """| Lookup File ID | Document ID | Scope | Year | Format | Signature | SHA | Source path | Detail |
|---|---|---|---|---|---|---|---|---|
| `FILE-2026-999999` | `DOC-2026-999999` | `court_variant` | `2026` | `pdf` | `signed` | `abc123` | `raw/court-documents/answer.pdf` | [[test]] |
""",
                encoding="utf-8",
            )
            pdf_path = root / "raw" / "court-documents" / "answer.pdf"
            pdf_path.parent.mkdir(parents=True)
            pdf_path.write_bytes(b"%PDF-1.4")
            db_path = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"
            graph.build_graph(root, db_path)
            con = sqlite3.connect(db_path)
            con.row_factory = sqlite3.Row
            try:
                resolved = server.resolve_source_file(root, con, "DOC-2026-999999")
            finally:
                con.close()

        self.assertEqual(resolved, pdf_path.resolve())

    def test_submit_action_rejects_unknown_document_without_writing_journal(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            (snapshots / "DOC-2026-000001.md").write_text(
                """---
document_id: DOC-2026-000001
snapshot_status: confirmed
document_kind: жалоба
procedural_role: исходящий_документ
semantic_role: complaint
document_date: 2026-07-29
accounting_date: 2026-07-29
confidence: confirmed
needs_review: false
chain_ids:
  - CHAIN-2026-000001
variant_ids: []
relationship_ids: []
---

# DOC-2026-000001

Жалоба.
""",
                encoding="utf-8",
            )
            registry = root / "registry"
            registry.mkdir()
            (registry / "deadlines.jsonl").write_text(
                json.dumps(
                    {
                        "deadline_id": "DL-2026-000001",
                        "title": "Контроль ответа",
                        "document_ids": ["DOC-2026-000001"],
                        "chain_ids": ["CHAIN-2026-000001"],
                        "deadline_type": "фссп_жалоба",
                        "deadline_status": "awaiting_response",
                        "filing_status": "presumed",
                        "control_date": "2026-08-12",
                        "calendar_sync_status": "pending",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            journal = registry / "control-actions.jsonl"
            journal.write_text("", encoding="utf-8")
            db_path = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"
            graph.build_graph(root, db_path)
            before = journal.read_text(encoding="utf-8")

            with self.assertRaisesRegex((LookupError, ValueError), "unknown document"):
                server.submit_action_event(
                    root,
                    db_path,
                    {
                        "event_type": "completed",
                        "action_id": "ACT-DEADLINE-DL-2026-000001",
                        "supporting_document_id": "DOC-2099-999999",
                    },
                )

            self.assertEqual(journal.read_text(encoding="utf-8"), before)

    def test_returns_none_when_snapshot_file_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            resolved = server.resolve_source_pdf(
                root, "wiki/document-snapshots/DOC-2026-000003.md"
            )

        self.assertIsNone(resolved)

    def test_returns_none_when_referenced_pdf_is_missing_on_disk(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "wiki" / "document-snapshots").mkdir(parents=True)
            snapshot = root / "wiki" / "document-snapshots" / "DOC-2026-000004.md"
            snapshot.write_text(
                "- primary_source_path: `raw/court-documents/missing.pdf`\n",
                encoding="utf-8",
            )

            resolved = server.resolve_source_pdf(
                root, "wiki/document-snapshots/DOC-2026-000004.md"
            )

        self.assertIsNone(resolved)

    def test_rejects_path_traversal_outside_root(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "vault"
            root.mkdir()
            (root / "wiki" / "document-snapshots").mkdir(parents=True)
            snapshot = root / "wiki" / "document-snapshots" / "DOC-2026-000005.md"
            snapshot.write_text(
                "- primary_source_path: `../outside.pdf`\n", encoding="utf-8"
            )
            (Path(temp_dir) / "outside.pdf").write_bytes(b"%PDF-1.4")

            resolved = server.resolve_source_pdf(
                root, "wiki/document-snapshots/DOC-2026-000005.md"
            )

        self.assertIsNone(resolved)

    def test_allows_source_file_through_workspace_raw_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_root = Path(temp_dir)
            root = temp_root / "vault"
            external = temp_root / "external-raw"
            root.mkdir()
            external.mkdir()
            (root / "raw").mkdir()
            (root / "raw" / "court-documents").symlink_to(external)
            pdf_path = external / "source.pdf"
            pdf_path.write_bytes(b"%PDF-1.4")

            resolved = server.allowlisted_workspace_file(
                root, "raw/court-documents/source.pdf"
            )

        self.assertEqual(resolved, root.resolve() / "raw" / "court-documents" / "source.pdf")


if __name__ == "__main__":
    unittest.main()
