"""The default path makes no network calls; network code is opt-in only."""

from __future__ import annotations

import ast
import socket
import urllib.request
from pathlib import Path

import pytest
from conftest import LONG_TEXT, write_docx

from extraction import (
    full_queue,
    hindsight_client,
    local_source_extraction,
    source_search,
    source_sync,
)
from extraction.config import Config
from extraction.dedupe import prepare as dedupe_prepare
from extraction.dedupe import reconcile
from extraction.segments import segment_queued
from extraction.source_search import LocalSourceSearch

PACKAGE = Path(__file__).resolve().parents[2] / "extraction"
# The only modules allowed to open connections (both opt-in, both flagged).
NETWORK_MODULES = {"hindsight_client", "typesafe_document_classifier"}
FORBIDDEN_ROOTS = {"socket", "http", "requests", "httpx", "ssl", "ftplib", "smtplib",
                   "aiohttp", "urllib3", "websockets"}


def imports_of(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


def test_only_the_two_opt_in_modules_import_a_network_client():
    for path in sorted(PACKAGE.glob("*.py")):
        names = imports_of(path)
        roots = {n.split(".")[0] for n in names}
        assert not roots & FORBIDDEN_ROOTS, f"{path.name} imports a raw network library"
        uses_request = "urllib.request" in names
        assert uses_request == (path.stem in NETWORK_MODULES), path.name


def test_the_classifier_is_not_imported_by_any_other_module():
    for path in sorted(PACKAGE.glob("*.py")):
        if path.stem == "typesafe_document_classifier":
            continue
        assert not any("typesafe" in n for n in imports_of(path)), path.name


@pytest.fixture
def no_network(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("network access attempted on the default path")

    monkeypatch.setattr(socket.socket, "connect", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    for var in ("GTA_HINDSIGHT_URL", "GTA_HINDSIGHT_API_KEY", "TYPESAFE_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    hindsight_client.disallow_network()


def test_default_pipeline_runs_with_the_network_blocked(cfg: Config, no_network):
    (cfg.sources_root / "notice.txt").write_text(LONG_TEXT)
    write_docx(cfg.sources_root / "letter.docx", [LONG_TEXT])
    (cfg.sources_root / "short.txt").write_text("Too short.")
    wiki = cfg.vault_root / "wiki"
    wiki.mkdir()
    (wiki / "note.md").write_text("A wiki note long enough to be queued as is.")

    local_source_extraction.snapshot(
        cfg, {"extract": [i["path"] for i in local_source_extraction.inventory(cfg)]}
    )
    report = source_sync.sync(cfg)
    assert report["admitted"] == 2

    full_queue.prepare(cfg.work_root, full_queue.export_markdown(cfg.vault_root))
    c = full_queue.connect(cfg.work_root)
    assert segment_queued(c) == 0
    dedupe_prepare(c, True)
    reconcile(c)
    result = LocalSourceSearch(cfg).search("Fictional notice hearing")
    assert result["evidence"]


def test_cli_entry_points_refuse_to_send_without_the_flag(cfg: Config, no_network):
    with pytest.raises(SystemExit) as feed:
        full_queue.main(["feed", "--vault", str(cfg.vault_root)])
    assert feed.value.code == 2
    with pytest.raises(SystemExit) as search:
        source_search.main(["query", "--vault", str(cfg.vault_root), "--hindsight"])
    assert search.value.code == 2


def test_hindsight_calls_are_blocked_until_allowed(no_network):
    with pytest.raises(hindsight_client.NetworkNotAllowed):
        hindsight_client.api("GET", "/x")
    hindsight_client.allow_network()
    try:
        # Allowed now, so the next failure is configuration, not policy.
        with pytest.raises(RuntimeError, match="GTA_HINDSIGHT_URL"):
            hindsight_client.api("GET", "/x")
    finally:
        hindsight_client.disallow_network()


def test_hindsight_url_must_be_http(monkeypatch):
    monkeypatch.setenv("GTA_HINDSIGHT_URL", "file:///etc")
    with pytest.raises(RuntimeError):
        hindsight_client.base_url()
    monkeypatch.setenv("GTA_HINDSIGHT_URL", "http://localhost:9999/v1/")
    assert hindsight_client.base_url() == "http://localhost:9999/v1"


def test_no_package_file_contains_an_ip_literal_or_default_host():
    import re

    ip = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
    for path in sorted(PACKAGE.glob("*.py")):
        found = ip.findall(path.read_text(encoding="utf-8"))
        assert not found, f"{path.name}: {found}"
