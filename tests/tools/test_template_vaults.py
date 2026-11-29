"""Run the tools on the empty vault template and on the fictional demo vault.

The vaults are ``templates/vault`` and ``examples/demo-vault`` of this
repository. Each test works on a temporary copy, so nothing is written into the
repository. The tests are skipped when a directory is absent. Set
``GTA_TEST_REPO_ROOT`` to run them against another checkout of the repository.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

import build_court_graph_registry as graph
import build_local_court_index as local_index
import court_control_actions as control_actions
import court_dashboard_data as dashboard
import court_deadline_rules as rules
import obsidian_court_cli as cli

REPO_ROOT = Path(
    os.environ.get("GTA_TEST_REPO_ROOT") or Path(__file__).resolve().parents[2]
)
VAULT_DIRS = {
    "empty-vault": REPO_ROOT / "templates" / "vault",
    "demo-vault": REPO_ROOT / "examples" / "demo-vault",
}
TODAY = dt.date(2026, 6, 1)


class VaultCopy:
    """Context manager that copies a fixture vault into a temporary folder."""

    def __init__(self, name: str) -> None:
        self.name = name
        source = VAULT_DIRS[name]
        if not source.is_dir():
            raise unittest.SkipTest(f"{source} is not present on this branch yet")
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "vault"
        shutil.copytree(source, self.root)

    def close(self) -> None:
        self._tmp.cleanup()


class EmptyVaultTest(unittest.TestCase):
    def setUp(self) -> None:
        self.vault = VaultCopy("empty-vault")
        self.addCleanup(self.vault.close)
        self.root = self.vault.root

    def test_graph_builder_builds_an_empty_graph(self) -> None:
        output = self.root / "derived" / "graph.sqlite"
        meta = graph.build_graph(self.root, output)
        self.assertEqual(meta["documents"], "0")
        self.assertEqual(meta["relations"], "0")
        self.assertEqual(meta["control_actions"], "0")
        with contextlib.closing(sqlite3.connect(output)) as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM documents").fetchone()[0], 0)

    def test_local_index_builds_an_empty_index(self) -> None:
        output = self.root / "derived" / "index.sqlite"
        meta = local_index.build_index(self.root, output)
        self.assertEqual(meta["documents"], "0")
        self.assertEqual(local_index.run_match_query(output, "anything*", 5), [])

    def test_deadline_rules_and_journal_accept_empty_registries(self) -> None:
        policy = rules.read_policy(self.root)
        self.assertTrue(policy["enabled"])
        controls, assessments = rules.compile_controls([], [], [], policy, [])
        self.assertEqual((controls, assessments), ([], {}))
        journal = self.root / graph.CONTROL_ACTIONS
        self.assertEqual(control_actions.read_events(journal), [])
        self.assertEqual(control_actions.fold_events([]), {})
        self.assertEqual(graph.read_deadlines(self.root / graph.DEADLINES), [])

    def test_cli_and_dashboard_payload_on_the_empty_graph(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(
                graph.main(["--root", str(self.root), "--no-duckdb", "--no-parquet"]), 0
            )
        payload = dashboard.build_dashboard_payload(self.root, today=TODAY.isoformat())
        self.assertEqual(payload["documents"], [])
        self.assertEqual(payload["deadlines"]["all"], [])
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            self.assertEqual(
                cli.main(["--root", str(self.root), "deadlines", "--bucket", "all"]), 0
            )
        self.assertEqual(buffer.getvalue(), "")


class DemoVaultTest(unittest.TestCase):
    def setUp(self) -> None:
        self.vault = VaultCopy("demo-vault")
        self.addCleanup(self.vault.close)
        self.root = self.vault.root
        self.output = self.root / "derived" / "graph.sqlite"
        self.meta = graph.build_graph(self.root, self.output)

    def query(self, sql: str) -> list[tuple]:
        with contextlib.closing(sqlite3.connect(self.output)) as con:
            return con.execute(sql).fetchall()

    def test_graph_counts_match_the_demo_content(self) -> None:
        self.assertEqual(self.meta["documents"], "7")
        self.assertEqual(self.meta["file_variants"], "8")
        self.assertEqual(self.meta["relations"], "6")
        self.assertEqual(self.meta["chains"], "2")
        self.assertEqual(self.meta["deadlines"], "3")
        self.assertEqual(self.meta["control_action_events"], "4")
        self.assertEqual(self.meta["snapshot_relation_ids_missing_from_index"], "0")
        self.assertEqual(self.meta["file_variant_index_rows_without_document"], "0")
        self.assertEqual(self.meta["file_variant_index_conflicting_rows"], "0")

    def test_variants_use_the_logical_source_prefix(self) -> None:
        # The binary originals are not part of the fixture; only their paths
        # and the plain-text original are.
        paths = {row[0] for row in self.query("SELECT source_path FROM file_variants")}
        self.assertEqual(
            paths,
            {
                "raw/sources/demo-case/0001-enforcement-order.pdf",
                "raw/sources/demo-case/0002-complaint.docx",
                "raw/sources/demo-case/0002-complaint-signed.pdf",
                "raw/sources/demo-case/0003-complaint-decision.pdf",
                "raw/sources/demo-case/0004-bank-letter.pdf",
                "raw/sources/demo-case/0005-scan-reply.pdf",
                "raw/sources/demo-case/0006-draft-complaint.docx",
                "raw/sources/demo-case/0007-submission-receipt.txt",
            },
        )
        self.assertTrue(graph.existing_workspace_file(
            self.root, "raw/sources/demo-case/0007-submission-receipt.txt"))

    def test_deadline_rules_assess_every_registry_deadline(self) -> None:
        count = self.query("SELECT COUNT(*) FROM deadline_assessments")[0][0]
        self.assertEqual(count, 3)
        for deadline_id, in self.query("SELECT deadline_id FROM deadlines"):
            with self.subTest(deadline=deadline_id):
                self.assertTrue(deadline_id.startswith("DL-2026-"))
        with contextlib.closing(sqlite3.connect(self.output)) as con:
            con.row_factory = sqlite3.Row
            fetched = dashboard.fetch_deadlines(con, TODAY)
        for item in fetched["all"]:
            self.assertIn("control_status", item)
            self.assertIn("calculation", item)

    def test_control_actions_fold_the_demo_journal(self) -> None:
        events = control_actions.read_events(self.root / graph.CONTROL_ACTIONS)
        self.assertEqual(len(events), 4)
        folded = control_actions.fold_events(events)
        states = {action_id: row["state"] for action_id, row in folded.items()}
        self.assertEqual(states["ACT-2026-000001"], "needs_decision")
        self.assertEqual(states["ACT-2026-000002"], "candidate_response_review")
        self.assertEqual(folded["ACT-2026-000001"]["supporting_document_id"], "DOC-2026-000003")
        stored = dict(self.query("SELECT action_id, state FROM control_actions"))
        self.assertEqual(stored["ACT-2026-000001"], "needs_decision")
        self.assertEqual(len(stored), 6)

    def test_local_index_and_full_text_search(self) -> None:
        index = self.root / "derived" / "index.sqlite"
        meta = local_index.build_index(self.root, index)
        self.assertEqual(meta["documents"], "7")
        self.assertEqual(meta["file_variants"], "8")
        hits = local_index.run_match_query(index, "complaint*", 10)
        self.assertTrue(hits)

    def test_dashboard_payload_builds_a_work_queue(self) -> None:
        payload = dashboard.build_dashboard_payload(
            self.root, self.output, today=TODAY.isoformat()
        )
        self.assertEqual(len(payload["documents"]), 7)
        self.assertEqual(payload["work_queue"]["total"], 6)
        counts = {c["id"]: c["count"] for c in payload["work_queue"]["categories"]}
        self.assertEqual(sum(counts.values()), 6)

    def test_cli_shows_a_document_and_a_chain(self) -> None:
        for command in (["doc", "DOC-2026-000002"], ["chain", "CHAIN-2026-000001"]):
            with self.subTest(command=command):
                buffer = io.StringIO()
                with contextlib.redirect_stdout(buffer):
                    code = cli.main(
                        ["--root", str(self.root), "--db", str(self.output), *command]
                    )
                self.assertEqual(code, 0)
                self.assertIn(command[1], buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
