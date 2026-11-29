#!/usr/bin/env python3
"""Regression tests for the local procedural graph builder."""

from __future__ import annotations

import contextlib
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path


import build_court_graph_registry as graph


SNAPSHOT_TEMPLATE = """---
document_id: {document_id}
snapshot_status: confirmed
document_kind: {document_kind}
procedural_role: {procedural_role}
semantic_role: {semantic_role}
document_date: 2026-07-29
accounting_date: 2026-07-29
author_authority: {author_authority}
target_authority: {target_authority}
confidence: confirmed
needs_review: false
chain_ids:
  - CHAIN-2026-999999
variant_ids: []
relationship_ids:
  - REL-2026-999999
---

# {document_id}

{body}
"""


class CourtGraphRegistryTest(unittest.TestCase):
    def test_enabled_auto_controls_and_live_clock_preserve_sources(self):
        import court_dashboard_data as dashboard
        from test_court_deadline_rules import POLICY
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            output=self._write_minimal_fixture(root)
            (root/'registry/deadline-policy.json').write_text(json.dumps({**POLICY, 'fallback_internal_control': {'days': 14, 'unit': 'calendar'}}))
            original=(root/graph.DEADLINES).read_bytes()
            path=root/'wiki/document-snapshots/DOC-2026-999997.md'
            path.write_text(SNAPSHOT_TEMPLATE.format(document_id='DOC-2026-999997',document_kind='жалоба',procedural_role='исходящий_документ',semantic_role='fssp_subordination_complaint',author_authority='частное лицо',target_authority='ФССП',body='Synthetic test'))
            meta=graph.build_graph(root,output)
            manifest=root/'manifest.json'
            graph.write_manifest(root,output,meta,manifest,None,None)
            self.assertEqual(json.loads(manifest.read_text())['deadline_rule_version'],graph.deadline_rules.VERSION)
            with contextlib.closing(sqlite3.connect(output)) as con:
                con.row_factory=sqlite3.Row
                self.assertEqual(con.execute('SELECT count(*) FROM deadline_assessments').fetchone()[0],2)
                self.assertEqual(con.execute("SELECT control_date FROM deadlines WHERE deadline_id='DL-2026-999999'").fetchone()[0],'2026-08-12')
                import datetime as dt
                before=dashboard.fetch_deadlines(con,dt.date(2026,8,12))
                after=dashboard.fetch_deadlines(con,dt.date(2026,8,13))
                self.assertTrue(all(d['control_status']=='due_today' for d in before['all']))
                self.assertTrue(all(d['control_status']=='control_overdue' for d in after['all']))
                self.assertTrue(all(a['display_state']=='control_overdue' for a in dashboard.fetch_actions(con,dt.date(2026,8,13))))
                con.execute("UPDATE control_actions SET state='needs_decision',supporting_document_id='DOC-2026-999997'")
                self.assertTrue(all(d['control_status']=='resolved' for d in dashboard.fetch_deadlines(con,dt.date(2026,8,13))['all']))
                self.assertTrue(all(a['display_state']=='needs_decision' for a in dashboard.fetch_actions(con,dt.date(2026,8,13))))
                con.execute("UPDATE deadline_assessments SET assessment_json=json_set(assessment_json,'$.terminal',json('true'))")
                con.execute("UPDATE control_actions SET state='awaiting_response',supporting_document_id='',source_event_id='REOPEN-TEST'")
                self.assertTrue(all(d['control_status']=='control_overdue' for d in dashboard.fetch_deadlines(con,dt.date(2026,8,13))['all']))
            self.assertEqual((root/graph.DEADLINES).read_bytes(),original)

    def test_projects_file_variant_registry_and_reports_unbound_rows(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = self._write_minimal_fixture(root)
            bound = root / "raw" / "court-documents" / "bound.pdf"
            bound.parent.mkdir(parents=True)
            bound.write_bytes(b"%PDF-1.4 bound")
            (bound.parent / "conflict.pdf").write_bytes(b"%PDF-1.4 later")
            (root / graph.FILE_VARIANT_INDEX).write_text(
                "## Раздел с историческим написанием шапки\n\n"
                "| Variant ID | Document ID | Signature | Role | Format | Modified | SHA | Source path |\n"
                "|---|---|---|---|---|---|---|---|\n"
                "| `FILE-2026-999001` | `DOC-2026-999999` | signed | primary | pdf | 2026-10-24 | abc |"
                " `raw/court-documents/bound.pdf` |\n"
                "| `FILE-2026-999002` | — | not_applicable | unattributed_source_file | txt | 2026-10-24 | def |"
                " `raw/court-documents/queue.txt` |\n"
                "| `FILE-2026-999003` | `DOC-2026-000001` | signed | primary | pdf | 2026-10-24 | ghi |"
                " `raw/court-documents/unknown-card.pdf` |\n"
                "\n## Раздел с текущим написанием шапки\n\n"
                "| file_id | document_id | signature_status | variant_role | ext | registered | sha16 | path |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
                "| `FILE-2026-999001` | `DOC-2026-999999` | signed | primary | pdf | 2026-10-24 | abc |"
                " `raw/court-documents/conflict.pdf` |\n",
                encoding="utf-8",
            )
            meta = graph.build_graph(root, output)
            with contextlib.closing(sqlite3.connect(output)) as con:
                rows = con.execute(
                    "SELECT variant_id, document_id, source_path, signature_status FROM file_variants"
                    " ORDER BY variant_id"
                ).fetchall()
            # Позднее датированное написание уточняет раннюю строку того же FILE.
            self.assertEqual(
                rows,
                [("FILE-2026-999001", "DOC-2026-999999", "raw/court-documents/conflict.pdf", "signed")],
            )
            self.assertEqual(meta["file_variant_index_rows"], "4")
            self.assertEqual(meta["file_variant_index_rows_without_document"], "1")
            self.assertEqual(meta["file_variant_index_conflicting_rows"], "1")
            self.assertEqual(meta["file_variants_projected_from_registry"], "1")

    def test_snapshot_declared_variant_wins_over_registry_row(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = self._write_minimal_fixture(root)
            snapshot = root / "wiki/document-snapshots/DOC-2026-999999.md"
            snapshot.write_text(
                snapshot.read_text(encoding="utf-8").replace(
                    "variant_ids: []", 'variant_ids: ["FILE-2026-999001"]'),
                encoding="utf-8",
            )
            (root / graph.FILE_VARIANT_INDEX).write_text(
                "| file_id | document_id | signature_status | variant_role | ext | registered | sha16 | path |\n"
                "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
                "| `FILE-2026-999001` | `DOC-2026-999999` | signed | primary | pdf | 2026-10-24 | abc |"
                " `raw/court-documents/registry.pdf` |\n",
                encoding="utf-8",
            )
            meta = graph.build_graph(root, output)
            with contextlib.closing(sqlite3.connect(output)) as con:
                count = con.execute(
                    "SELECT COUNT(*) FROM file_variants WHERE variant_id='FILE-2026-999001'"
                ).fetchone()[0]
            self.assertEqual(count, 1)
            self.assertEqual(meta["file_variants_projected_from_registry"], "0")

    def test_includes_explicit_lookup_variant_but_not_unmapped_source(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = self._write_minimal_fixture(root)
            (root / graph.FILE_LOOKUP_INDEX).write_text(
                '| Lookup File ID | Document ID | Format | Signature | Source path |\n'
                '|---|---|---|---|---|\n'
                '| FILE-2026-999998 | DOC-2026-999999 | pdf | unknown | raw/court-documents/known.pdf |\n'
                '| FILE-2026-999997 | _unmapped | pdf | unknown | raw/court-documents/review.pdf |\n', encoding='utf-8')
            graph.build_graph(root, output)
            with contextlib.closing(sqlite3.connect(output)) as con:
                self.assertEqual(con.execute('SELECT variant_id,document_id FROM file_variants').fetchall(),
                    [('FILE-2026-999998', 'DOC-2026-999999')])

    def _write_minimal_fixture(self, root: Path) -> Path:
        snapshots = root / "wiki" / "document-snapshots"
        snapshots.mkdir(parents=True)
        (snapshots / "DOC-2026-999999.md").write_text(
            SNAPSHOT_TEMPLATE.format(
                document_id="DOC-2026-999999",
                document_kind="жалоба",
                procedural_role="исходящий_документ",
                semantic_role="complaint",
                author_authority="частное лицо",
                target_authority="ФССП",
                body="Жалоба на постановление.",
            ),
            encoding="utf-8",
        )
        registry = root / "registry"
        registry.mkdir()
        (registry / "deadlines.jsonl").write_text(
            json.dumps(
                {
                    "deadline_id": "DL-2026-999999",
                    "title": "Контроль ответа на жалобу",
                    "document_ids": ["DOC-2026-999999"],
                    "chain_ids": ["CHAIN-2026-999999"],
                    "deadline_type": "фссп_жалоба",
                    "deadline_status": "awaiting_response",
                    "filing_status": "presumed",
                    "filing_date": "2026-07-29",
                    "control_date": "2026-08-12",
                    "calendar_sync_status": "pending",
                },
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
        return root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"

    def test_builds_typed_directed_relation_and_presumed_deadline(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            (snapshots / "DOC-2026-999998.md").write_text(
                SNAPSHOT_TEMPLATE.format(
                    document_id="DOC-2026-999998",
                    document_kind="постановление",
                    procedural_role="входящий_ответ",
                    semantic_role="substantive_response",
                    author_authority="ФССП",
                    target_authority="частное лицо",
                    body="Постановление об отказе.",
                ),
                encoding="utf-8",
            )
            (snapshots / "DOC-2026-999999.md").write_text(
                SNAPSHOT_TEMPLATE.format(
                    document_id="DOC-2026-999999",
                    document_kind="жалоба",
                    procedural_role="исходящий_документ",
                    semantic_role="complaint",
                    author_authority="частное лицо",
                    target_authority="ФССП",
                    body="Жалоба на постановление.",
                ),
                encoding="utf-8",
            )
            (root / "wiki" / "document-relationship-index.md").write_text(
                """# Relations

| Relationship ID | Type | From | To | Chain ID | Anchor | Direction confidence | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| `REL-2026-999999` | `challenges` | `DOC-2026-999999` | `DOC-2026-999998` | `CHAIN-2026-999999` | `A-1` | `confirmed` | `confirmed` | Complaint expressly challenges the act. |
""",
                encoding="utf-8",
            )
            registry = root / "registry"
            registry.mkdir()
            (registry / "deadlines.jsonl").write_text(
                json.dumps(
                    {
                        "deadline_id": "DL-2026-999999",
                        "title": "Контроль ответа на жалобу",
                        "document_ids": ["DOC-2026-999999"],
                        "chain_ids": ["CHAIN-2026-999999"],
                        "deadline_type": "фссп_жалоба",
                        "deadline_status": "awaiting_response",
                        "filing_status": "presumed",
                        "filing_date": "2026-07-29",
                        "control_date": "2026-08-12",
                        "calendar_sync_status": "pending",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )

            output = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"
            meta = graph.build_graph(root, output)

            self.assertEqual(meta["documents"], "2")
            self.assertEqual(meta["relations"], "1")
            con = sqlite3.connect(output)
            try:
                relation = con.execute(
                    "SELECT source_node_id, target_node_id, relation_type, confidence FROM relations"
                ).fetchone()
                self.assertEqual(
                    relation,
                    ("DOC-2026-999999", "DOC-2026-999998", "challenges", "confirmed"),
                )
                deadline = con.execute(
                    "SELECT filing_status, control_date, calendar_sync_status FROM deadlines"
                ).fetchone()
                self.assertEqual(deadline, ("presumed", "2026-08-12", "pending"))
            finally:
                con.close()

    def test_rejects_conflicting_definitions_for_one_relation_id(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            relation_file = root / "wiki" / "document-relationship-index.md"
            relation_file.parent.mkdir(parents=True)
            relation_file.write_text(
                """| Relationship ID | Type | From | To | Chain ID | Anchor | Direction confidence | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| `REL-2026-999997` | `challenges` | `DOC-2026-999999` | `DOC-2026-999998` | `CHAIN-2026-999999` | `A-1` | `confirmed` | `confirmed` | First. |
| `REL-2026-999997` | `responds_to` | `DOC-2026-999998` | `DOC-2026-999999` | `CHAIN-2026-999999` | `A-1` | `confirmed` | `confirmed` | Conflict. |
""",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "conflicting definitions"):
                graph.parse_relationship_index(relation_file)

    def test_parses_tabular_chain_addendum(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "wiki" / "procedural-chain-registry.md"
            registry.parent.mkdir(parents=True)
            registry.write_text(
                """| Chain ID | Subject | Type | Anchor document | Anchor number | Status | Documents | Relationships | Next action |
|---|---|---|---|---|---|---|---|---|
| `CHAIN-2026-999999` | Example process | `судебное_обжалование` | `DOC-2026-999999` | `A-1` | `active` | DOC-2026-999999, DOC-2026-999998 | REL-2026-999999 | inspect source |
""",
                encoding="utf-8",
            )

            records = graph.parse_chain_registry(registry)

            self.assertEqual(records["CHAIN-2026-999999"]["chain_subject"], "Example process")
            self.assertEqual(records["CHAIN-2026-999999"]["chain_type"], "судебное_обжалование")
            self.assertEqual(records["CHAIN-2026-999999"]["anchor_document"], "DOC-2026-999999")
            self.assertEqual(records["CHAIN-2026-999999"]["documents"], ["DOC-2026-999999", "DOC-2026-999998"])

    def test_merges_chain_update_without_erasing_existing_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            registry = Path(temp_dir) / "wiki" / "procedural-chain-registry.md"
            registry.parent.mkdir(parents=True)
            registry.write_text(
                """### CHAIN-2026-999999
```yaml
chain_id: CHAIN-2026-999999
chain_subject: original process
chain_type: judicial_review
anchor_document: DOC-2026-999999
documents:
  - DOC-2026-999999
```

### CHAIN-2026-999999 Update
```yaml
chain_id: CHAIN-2026-999999
added_documents:
  - DOC-2026-999998
current_status: response_received
```
""",
                encoding="utf-8",
            )

            record = graph.parse_chain_registry(registry)["CHAIN-2026-999999"]

            self.assertEqual(record["chain_subject"], "original process")
            self.assertEqual(record["anchor_document"], "DOC-2026-999999")
            self.assertEqual(record["current_status"], "response_received")
            self.assertEqual(record["documents"], ["DOC-2026-999999", "DOC-2026-999998"])

    def test_build_materializes_updated_deadline_action(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            output = self._write_minimal_fixture(root)
            (root / "registry" / "control-actions.jsonl").write_text(
                json.dumps(
                    {
                        "event_id": "ACTEV-2026-999999",
                        "action_id": "ACT-DEADLINE-DL-2026-999999",
                        "event_type": "updated",
                        "recorded_at": "2026-07-30T00:00:00+00:00",
                        "recorded_by": "test",
                        "track_type": "administrative_appeal",
                        "track_id": "TRACK-2026-999999",
                        "stage_id": "STAGE-2026-999999",
                        "action_type": "await_response",
                        "state": "awaiting_response",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            graph.build_graph(root, output)
            con = sqlite3.connect(output)
            try:
                self.assertEqual(
                    con.execute(
                        "SELECT track_type, track_id, state FROM control_actions WHERE action_id = ?",
                        ("ACT-DEADLINE-DL-2026-999999",),
                    ).fetchone(),
                    ("administrative_appeal", "TRACK-2026-999999", "awaiting_response"),
                )
            finally:
                con.close()

    def test_build_enriches_variant_source_path_from_file_lookup_index(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            (snapshots / "DOC-2026-999999.md").write_text(
                SNAPSHOT_TEMPLATE.replace("variant_ids: []", 'variant_ids: ["FILE-2026-999999"]').format(
                    document_id="DOC-2026-999999",
                    document_kind="ответ",
                    procedural_role="входящий_ответ",
                    semantic_role="substantive_response",
                    author_authority="ФССП",
                    target_authority="частное лицо",
                    body="Ответ по жалобе.",
                ),
                encoding="utf-8",
            )
            (root / "wiki" / "file-lookup-index.md").write_text(
                """# File Lookup Index

| Metric | Value |
|---|---:|
| `total_lookup_rows` | 1 |

| Lookup File ID | Document ID | Scope | Year | Format | Signature | SHA | Source path | Detail |
|---|---|---|---|---|---|---|---|---|
| `FILE-2026-999999` | `DOC-2026-999999` | `court_variant` | `2026` | `pdf` | `signed` | `abc123` | `raw/court-documents/answer.pdf` | [[test]] |
""",
                encoding="utf-8",
            )
            output = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"

            graph.build_graph(root, output)

            con = sqlite3.connect(output)
            try:
                self.assertEqual(
                    con.execute(
                        "SELECT file_type, signature_status, source_path FROM file_variants WHERE variant_id = ?",
                        ("FILE-2026-999999",),
                    ).fetchone(),
                    ("pdf", "signed", "raw/court-documents/answer.pdf"),
                )
            finally:
                con.close()

    def test_build_creates_source_variant_from_snapshot_raw_path(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            source = root / "raw" / "court-documents" / "notice.docx"
            source.parent.mkdir(parents=True)
            source.write_bytes(b"docx")
            (snapshots / "DOC-2026-999999.md").write_text(
                SNAPSHOT_TEMPLATE.format(
                    document_id="DOC-2026-999999",
                    document_kind="уведомление",
                    procedural_role="входящий_ответ",
                    semantic_role="notice",
                    author_authority="ФССП",
                    target_authority="частное лицо",
                    body="- `raw/court-documents/notice.docx`",
                ),
                encoding="utf-8",
            )
            output = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"

            graph.build_graph(root, output)

            con = sqlite3.connect(output)
            try:
                self.assertEqual(
                    con.execute(
                        "SELECT file_type, source_path FROM file_variants WHERE document_id = ?",
                        ("DOC-2026-999999",),
                    ).fetchone(),
                    ("docx", "raw/court-documents/notice.docx"),
                )
            finally:
                con.close()

    def test_build_repairs_stale_variant_path_when_basename_match_is_unambiguous(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            actual = root / "raw" / "court-documents" / "NIKULINSKY FIX Ма-388:26" / "signed" / "notice.pdf"
            actual.parent.mkdir(parents=True)
            actual.write_bytes(b"%PDF-1.4")
            (snapshots / "DOC-2026-999999.md").write_text(
                SNAPSHOT_TEMPLATE.replace("variant_ids: []", 'variant_ids: ["FILE-2026-999999"]').format(
                    document_id="DOC-2026-999999",
                    document_kind="уведомление",
                    procedural_role="входящий_ответ",
                    semantic_role="notice",
                    author_authority="ФССП",
                    target_authority="частное лицо",
                    body="Уведомление.",
                ),
                encoding="utf-8",
            )
            (root / "wiki" / "file-lookup-index.md").write_text(
                """| Lookup File ID | Document ID | Scope | Year | Format | Signature | SHA | Source path | Detail |
|---|---|---|---|---|---|---|---|---|
| `FILE-2026-999999` | `DOC-2026-999999` | `court_variant` | `2026` | `pdf` | `signed` | `abc123` | `raw/court-documents/NIKULINSKY FIX/signed/notice.pdf` | [[test]] |
""",
                encoding="utf-8",
            )
            output = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"

            graph.build_graph(root, output)

            con = sqlite3.connect(output)
            try:
                self.assertEqual(
                    con.execute(
                        "SELECT source_path FROM file_variants WHERE variant_id = ?",
                        ("FILE-2026-999999",),
                    ).fetchone(),
                    ("raw/court-documents/NIKULINSKY FIX Ма-388:26/signed/notice.pdf",),
                )
            finally:
                con.close()

    def test_build_repairs_absolute_path_to_workspace_copy_by_basename(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            actual = root / "raw" / "court-documents" / "scan.pdf"
            actual.parent.mkdir(parents=True)
            actual.write_bytes(b"%PDF-1.4")
            (snapshots / "DOC-2026-999999.md").write_text(
                SNAPSHOT_TEMPLATE.replace("variant_ids: []", 'variant_ids: ["FILE-2026-999999"]').format(
                    document_id="DOC-2026-999999",
                    document_kind="акт",
                    procedural_role="входящий_ответ",
                    semantic_role="act",
                    author_authority="ФССП",
                    target_authority="частное лицо",
                    body="Акт.",
                ),
                encoding="utf-8",
            )
            (root / "wiki" / "file-lookup-index.md").write_text(
                """| Lookup File ID | Document ID | Scope | Year | Format | Signature | SHA | Source path | Detail |
|---|---|---|---|---|---|---|---|---|
| `FILE-2026-999999` | `DOC-2026-999999` | `court_variant` | `2026` | `pdf` | `unknown` | `abc123` | `/srv/scans/scan.pdf` | [[test]] |
""",
                encoding="utf-8",
            )
            output = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"

            graph.build_graph(root, output)

            con = sqlite3.connect(output)
            try:
                self.assertEqual(
                    con.execute(
                        "SELECT source_path FROM file_variants WHERE variant_id = ?",
                        ("FILE-2026-999999",),
                    ).fetchone(),
                    ("raw/court-documents/scan.pdf",),
                )
            finally:
                con.close()

    def test_build_falls_back_to_ocr_markdown_when_pdf_source_is_missing(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshots = root / "wiki" / "document-snapshots"
            snapshots.mkdir(parents=True)
            ocr = root / "raw" / "DORG COURT NEW Ма-422:2026" / "order.md"
            ocr.parent.mkdir(parents=True)
            ocr.write_text("OCR", encoding="utf-8")
            (snapshots / "DOC-2026-999999.md").write_text(
                SNAPSHOT_TEMPLATE.replace("variant_ids: []", 'variant_ids: ["FILE-2026-999999"]').format(
                    document_id="DOC-2026-999999",
                    document_kind="судебный_акт",
                    procedural_role="судебное_рассмотрение",
                    semantic_role="court_act",
                    author_authority="суд",
                    target_authority="not_applicable",
                    body="Определение.",
                ),
                encoding="utf-8",
            )
            (root / "wiki" / "file-lookup-index.md").write_text(
                """| Lookup File ID | Document ID | Scope | Year | Format | Signature | SHA | Source path | Detail |
|---|---|---|---|---|---|---|---|---|
| `FILE-2026-999999` | `DOC-2026-999999` | `court_variant` | `2026` | `pdf` | `unknown` | `abc123` | `raw/court-documents/DORG COURT NEW/order.pdf` | [[test]] |
""",
                encoding="utf-8",
            )
            output = root / "derived" / "court-graph" / "sqlite" / "court_graph.sqlite"

            graph.build_graph(root, output)

            con = sqlite3.connect(output)
            try:
                self.assertEqual(
                    con.execute(
                        "SELECT file_type, source_path FROM file_variants WHERE variant_id = ?",
                        ("FILE-2026-999999",),
                    ).fetchone(),
                    ("md", "raw/DORG COURT NEW Ма-422:2026/order.md"),
                )
            finally:
                con.close()

    def test_build_rejects_event_with_unknown_supporting_document(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            output = self._write_minimal_fixture(root)
            (root / "registry" / "control-actions.jsonl").write_text(
                json.dumps(
                    {
                        "event_id": "ACTEV-2026-999999",
                        "action_id": "ACT-DEADLINE-DL-2026-999999",
                        "event_type": "completed",
                        "recorded_at": "2026-07-30T00:00:00+00:00",
                        "recorded_by": "test",
                        "supporting_document_id": "DOC-2099-999999",
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "unknown document"):
                graph.build_graph(root, output)

    def test_build_rejects_event_with_unknown_deadline(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            output = self._write_minimal_fixture(root)
            (root / "registry" / "control-actions.jsonl").write_text(
                json.dumps(
                    {
                        "event_id": "ACTEV-2026-999999",
                        "action_id": "ACT-2026-999999",
                        "event_type": "created",
                        "recorded_at": "2026-07-30T00:00:00+00:00",
                        "recorded_by": "test",
                        "deadline_ids": ["DL-2099-999999"],
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "unknown deadline"):
                graph.build_graph(root, output)

    def test_build_rejects_event_with_unknown_chain(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            output = self._write_minimal_fixture(root)
            (root / "registry" / "control-actions.jsonl").write_text(
                json.dumps(
                    {
                        "event_id": "ACTEV-2026-999999",
                        "action_id": "ACT-2026-999999",
                        "event_type": "created",
                        "recorded_at": "2026-07-30T00:00:00+00:00",
                        "recorded_by": "test",
                        "chain_ids": ["CHAIN-2099-999999"],
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "unknown chain"):
                graph.build_graph(root, output)


if __name__ == "__main__":
    unittest.main()
