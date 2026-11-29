"""Tests for the configuration layer of the vault tools."""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build_court_graph_registry as graph
import court_dashboard_data as dashboard
import court_deadline_rules as rules
import obsidian_court_cli as cli
import run_court_dashboard as server
import vault_config

SNAPSHOT = """---
document_id: DOC-2026-900001
snapshot_status: confirmed
document_kind: жалоба
procedural_role: исходящий_документ
semantic_role: complaint
document_date: 2026-07-29
accounting_date: 2026-07-29
author_authority: частное лицо
target_authority: ФССП
needs_review: false
chain_ids: []
variant_ids: []
relationship_ids: []
---

# DOC-2026-900001

Тестовое обращение.
"""


def make_vault(root: Path) -> None:
    folder = root / "wiki" / "document-snapshots"
    folder.mkdir(parents=True)
    (folder / "DOC-2026-900001.md").write_text(SNAPSHOT, encoding="utf-8")


class VaultRootTest(unittest.TestCase):
    def test_explicit_root_wins_over_environment(self) -> None:
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            with mock.patch.dict("os.environ", {"GTA_VAULT_ROOT": first}):
                self.assertEqual(vault_config.vault_root(second), Path(second).resolve())
                self.assertEqual(vault_config.vault_root(), Path(first).resolve())

    def test_falls_back_to_current_directory(self) -> None:
        self.assertEqual(vault_config.vault_root(), Path.cwd().resolve())

    def test_root_is_found_from_a_subfolder_with_wiki_index(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root / "wiki").mkdir()
            (root / "wiki" / "index.md").write_text("# index\n", encoding="utf-8")
            (root / "wiki" / "deep").mkdir()
            with mock.patch("pathlib.Path.cwd", return_value=root / "wiki" / "deep"):
                self.assertEqual(vault_config.vault_root(), root)

    def test_runtime_dir_holds_the_source_inventory(self) -> None:
        root = Path("/vault")
        self.assertEqual(
            vault_config.source_inventory_path(root),
            root / ".gta-runtime" / "source-inventory.json",
        )
        with mock.patch.dict("os.environ", {"GTA_RUNTIME_DIR": "/run/gta"}):
            self.assertEqual(
                vault_config.source_inventory_path(root),
                Path("/run/gta/source-inventory.json"),
            )

    def test_registry_paths_can_be_overridden(self) -> None:
        self.assertEqual(
            vault_config.layout_path("deadlines"), Path("registry/deadlines.jsonl")
        )
        with mock.patch.dict("os.environ", {"GTA_DEADLINES": "other/dl.jsonl"}):
            self.assertEqual(vault_config.layout_path("deadlines"), Path("other/dl.jsonl"))

    def test_timezone_is_configurable(self) -> None:
        self.assertEqual(str(vault_config.timezone()), "Europe/Moscow")
        with mock.patch.dict("os.environ", {"GTA_TIMEZONE": "UTC"}):
            self.assertEqual(str(vault_config.timezone()), "UTC")
            self.assertIsInstance(rules.today_local(), dt.date)


class SourcesRootTest(unittest.TestCase):
    def test_default_keeps_raw_inside_the_vault(self) -> None:
        root = Path("/vault")
        self.assertEqual(
            vault_config.resolve_source_path(root, "raw/sources/a/b.pdf"),
            root / "raw/sources/a/b.pdf",
        )

    def test_rejects_absolute_and_parent_paths(self) -> None:
        root = Path("/vault")
        self.assertIsNone(vault_config.resolve_source_path(root, "/etc/passwd"))
        self.assertIsNone(vault_config.resolve_source_path(root, "raw/sources/../x"))

    def test_sources_root_replaces_only_the_raw_prefix(self) -> None:
        with tempfile.TemporaryDirectory() as vault, tempfile.TemporaryDirectory() as sources:
            root = Path(vault).resolve()
            with mock.patch.dict("os.environ", {"GTA_SOURCES_ROOT": sources}):
                self.assertEqual(
                    vault_config.resolve_source_path(root, "raw/sources/a.pdf"),
                    Path(sources).resolve() / "a.pdf",
                )
                self.assertEqual(
                    vault_config.resolve_source_path(root, "wiki/n.md"), root / "wiki/n.md"
                )
                self.assertEqual(
                    vault_config.resolve_source_path(root, "raw/other/x.pdf"),
                    root / "raw/other/x.pdf",
                )

    def test_symlinked_raw_sources_wins_over_the_variable(self) -> None:
        with tempfile.TemporaryDirectory() as vault, tempfile.TemporaryDirectory() as sources:
            root = Path(vault).resolve()
            (root / "raw").mkdir()
            (root / "raw" / "sources").symlink_to(sources)
            with mock.patch.dict("os.environ", {"GTA_SOURCES_ROOT": "/elsewhere"}):
                self.assertEqual(
                    vault_config.resolve_source_path(root, "raw/sources/a.pdf"),
                    root / "raw/sources/a.pdf",
                )

    def test_dashboard_serves_files_from_the_sources_root(self) -> None:
        with tempfile.TemporaryDirectory() as vault, tempfile.TemporaryDirectory() as sources:
            root = Path(vault).resolve()
            (Path(sources) / "court-documents").mkdir()
            original = Path(sources) / "court-documents" / "a.pdf"
            original.write_bytes(b"%PDF-1.4")
            with mock.patch.dict("os.environ", {"GTA_SOURCES_ROOT": sources}):
                found = server.allowlisted_workspace_file(root, "raw/sources/court-documents/a.pdf")
                self.assertEqual(found, original.resolve())
                self.assertIsNone(
                    server.allowlisted_workspace_file(root, "raw/sources/../../outside.pdf")
                )

    def test_graph_indexes_originals_found_under_the_sources_root(self) -> None:
        with tempfile.TemporaryDirectory() as vault, tempfile.TemporaryDirectory() as sources:
            root = Path(vault).resolve()
            (Path(sources) / "court-documents").mkdir()
            (Path(sources) / "court-documents" / "answer.pdf").write_bytes(b"%PDF-1.4")
            with mock.patch.dict("os.environ", {"GTA_SOURCES_ROOT": sources}):
                index = graph.build_basename_index(root)
                self.assertEqual(
                    index["answer.pdf"], ["raw/sources/court-documents/answer.pdf"]
                )
                self.assertTrue(
                    graph.existing_workspace_file(
                        root, "raw/sources/court-documents/answer.pdf"
                    )
                )
                self.assertEqual(
                    graph.repair_source_path(root, "raw/sources/answer.pdf", index),
                    "raw/sources/court-documents/answer.pdf",
                )


class AuthorityAliasTest(unittest.TestCase):
    def tearDown(self) -> None:
        dashboard.configure_authority_aliases(Path(tempfile.gettempdir()) / "no-such-vault")

    def write_aliases(self, root: Path, payload: dict) -> None:
        (root / "registry").mkdir(exist_ok=True)
        (root / "registry" / "authority-aliases.json").write_text(
            json.dumps(payload, ensure_ascii=False), encoding="utf-8"
        )

    def test_without_alias_file_text_is_kept_except_national_service(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            dashboard.configure_authority_aliases(Path(folder))
            self.assertEqual(dashboard.normalize_authority("частное лицо"), "частное лицо")
            self.assertEqual(
                dashboard.normalize_authority("Федеральная служба судебных приставов"),
                "ФССП России",
            )
            self.assertEqual(dashboard.normalize_authority("ФССП России."), "ФССП России")

    def test_alias_file_adds_owner_and_regional_rules(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.write_aliases(
                root,
                {
                    "owner": {"name": "Образцов Иван Петрович", "labels": ["частное лицо"]},
                    "rules": [
                        {
                            "canonical": "Образцовое ОСП",
                            "all": ["образцов", "фссп"],
                            "any": ["осп", "отдел"],
                        },
                        {"canonical": "Тестовая прокуратура", "exact": ["прокуратура г. теста"]},
                    ],
                },
            )
            dashboard.configure_authority_aliases(root)
            normalize = dashboard.normalize_authority
            self.assertEqual(normalize("Частное лицо"), "Образцов Иван Петрович")
            self.assertEqual(normalize("Образцовое отделение ФССП"), "Образцовое ОСП")
            self.assertEqual(normalize("Прокуратура г. Теста"), "Тестовая прокуратура")
            self.assertEqual(normalize("Иной орган"), "Иной орган")

    def test_malformed_alias_file_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            self.write_aliases(Path(folder), ["not", "an", "object"])  # type: ignore[arg-type]
            with self.assertRaises(ValueError):
                dashboard.load_authority_aliases(Path(folder))


class ConnectionTest(unittest.TestCase):
    def test_connect_context_manager_closes_the_connection(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "graph.sqlite"
            sqlite3.connect(db_path).close()
            with dashboard.connect(db_path) as con:
                con.execute("SELECT 1")
            with self.assertRaises(sqlite3.ProgrammingError):
                con.execute("SELECT 1")


class CommandLineTest(unittest.TestCase):
    def test_graph_main_uses_the_vault_root_from_the_environment(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            make_vault(root)
            with mock.patch.dict("os.environ", {"GTA_VAULT_ROOT": folder}):
                with contextlib.redirect_stdout(io.StringIO()):
                    code = graph.main(["--no-duckdb", "--no-parquet"])
            self.assertEqual(code, 0)
            database = root / "derived/court-graph/sqlite/court_graph.sqlite"
            self.assertTrue(database.is_file())
            manifest = json.loads(
                (root / "derived/court-graph/manifest/latest.json").read_text("utf-8")
            )
            self.assertEqual(manifest["counts"]["documents"], 1)

    def test_obsidian_open_prints_uri_for_the_configured_vault_name(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            make_vault(root)
            with contextlib.redirect_stdout(io.StringIO()):
                graph.main(["--root", folder, "--no-duckdb", "--no-parquet"])
            buffer = io.StringIO()
            with mock.patch.dict("os.environ", {"GTA_OBSIDIAN_VAULT_NAME": "My Vault"}):
                with contextlib.redirect_stdout(buffer):
                    code = cli.main(
                        ["--root", folder, "open", "DOC-2026-900001", "--print-only"]
                    )
            self.assertEqual(code, 0)
            self.assertTrue(
                buffer.getvalue().startswith("obsidian://open?vault=My%20Vault&file=")
            )

    def test_cli_search_finds_snapshot_text(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            make_vault(Path(folder))
            with contextlib.redirect_stdout(io.StringIO()):
                graph.main(["--root", folder, "--no-duckdb", "--no-parquet"])
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                cli.main(["--root", folder, "search", "обращение"])
            self.assertIn("DOC-2026-900001", buffer.getvalue())

    def test_open_with_system_honours_override(self) -> None:
        with mock.patch.dict("os.environ", {"GTA_OPEN_COMMAND": "my-opener --flag"}):
            with mock.patch("subprocess.run") as run:
                vault_config.open_with_system("file.pdf")
        run.assert_called_once_with(["my-opener", "--flag", "file.pdf"], check=False)

    def test_historical_review_year_comes_from_the_policy(self) -> None:
        policy = {
            "enabled": True,
            "clock": "document_date_as_filing",
            "historical_review_before_year": 2024,
        }
        document = dict(
            document_id="DOC-A", document_date="2025-01-10", procedural_role="исходящий",
            document_kind="жалоба", semantic_role="fssp_subordination_complaint",
        )
        issues = rules.assess({"deadline_id": "D"}, document, {"DOC-A"}, policy)["issues"]
        self.assertFalse(any("Историческая" in item for item in issues))
        strict = dict(policy, historical_review_before_year=2026)
        issues = rules.assess({"deadline_id": "D"}, document, {"DOC-A"}, strict)["issues"]
        self.assertTrue(any("Историческая" in item for item in issues))


if __name__ == "__main__":
    unittest.main()
