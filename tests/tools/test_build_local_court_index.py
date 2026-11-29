#!/usr/bin/env python3
"""Smoke tests for the local index builder."""

from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path


import build_local_court_index as builder


class LocalCourtIndexTest(unittest.TestCase):
    def test_builds_searchable_index_from_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            snapshot_dir = root / "wiki" / "document-snapshots"
            snapshot_dir.mkdir(parents=True)
            (snapshot_dir / "DOC-2026-999999.md").write_text(
                """---
document_id: DOC-2026-999999
snapshot_status: reviewed
document_kind: жалоба
procedural_role: исходящий_документ
semantic_role: complaint
outcome: pending
next_action: track_response
document_date: 2026-07-29
accounting_date: 2026-07-29
author_person: Tester
author_authority: частное лицо
target_authority: Образцовый районный суд города Тестограда
target_addressee:
target_person:
submission_number: TEST-1
registration_number: TEST-1
related_enforcement_number:
current_status: sent
confidence: confirmed
needs_review: false
chain_ids:
  - CHAIN-2026-999999
variant_ids:
  - FILE-2026-999999
relationship_ids:
  - REL-2026-999999
---

# DOC-2026-999999

Жалоба о задолженности и нарушении срока.

## Связи

- variant_ids:
  - FILE-2026-999999: pdf, signed, `raw/court-documents/test.pdf`
""",
                encoding="utf-8",
            )
            output = root / "derived" / "local-index" / "test.sqlite"

            meta = builder.build_index(root, output)

            self.assertEqual(meta["documents"], "1")
            con = sqlite3.connect(output)
            try:
                row = con.execute("SELECT document_kind, needs_review FROM documents").fetchone()
                self.assertEqual(row, ("жалоба", 0))
                source_row = con.execute("SELECT source_path FROM file_variants").fetchone()
                self.assertEqual(source_row, ("raw/court-documents/test.pdf",))
                hits = builder.run_match_query(output, "задолженности*", 10)
                self.assertEqual(len(hits), 1)
            finally:
                con.close()

    def test_indexes_declared_wiki_variant_without_treating_note_links_as_sources(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            folder = root / "wiki" / "document-snapshots"
            folder.mkdir(parents=True)
            (folder / "DOC-2026-999997.md").write_text(
                "---\ndocument_id: DOC-2026-999997\n"
                'variant_ids: ["FILE-2026-999996", "FILE-2026-999995"]\n'
                "---\n\n# Test\n\n"
                "- FILE-2026-999996: pdf, unknown, `raw/court-documents/source.pdf`\n"
                "- FILE-2026-999995: pdf, unknown, `wiki/outgoing-documents/submitted.pdf`\n"
                "Reference note: `wiki/analysis/context.md`\n",
                encoding="utf-8",
            )
            output = root / "index.sqlite"
            builder.build_index(root, output)
            expected = {"raw/court-documents/source.pdf", "wiki/outgoing-documents/submitted.pdf"}
            con = sqlite3.connect(output)
            try:
                self.assertEqual({r[0] for r in con.execute("SELECT source_path FROM file_variants")}, expected)
                self.assertEqual({r[0] for r in con.execute("SELECT source_path FROM source_paths")}, expected)
            finally:
                con.close()

    def test_parses_inline_frontmatter_lists(self) -> None:
        text = """---
document_id: DOC-2026-999998
chain_ids: ["CHAIN-2026-999998"]
variant_ids: ["FILE-2026-999998", "FILE-2026-999997"]
relationship_ids: []
---

# DOC-2026-999998
"""

        frontmatter, _ = builder.parse_frontmatter(text)

        self.assertEqual(frontmatter["chain_ids"], ["CHAIN-2026-999998"])
        self.assertEqual(frontmatter["variant_ids"], ["FILE-2026-999998", "FILE-2026-999997"])
        self.assertEqual(frontmatter["relationship_ids"], [])


if __name__ == "__main__":
    unittest.main()
