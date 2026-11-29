"""Completeness audit and the catalogue of originals."""

from __future__ import annotations

import json
from pathlib import Path

from dashboard import completeness
from dashboard.settings import Settings
from dashboard_support import Client, serve

SOURCES = "raw/sources/demo-case"


def test_pages_say_the_audit_is_not_built_yet(client: Client) -> None:
    status, body, _ = client.request("GET", "/api/coverage")
    assert status == 404
    assert "--audit" in json.loads(body)["reason"]
    assert client.request("GET", "/api/sources")[0] == 404
    assert b"--audit" in client.request("GET", "/coverage")[1]
    assert b"--audit" in client.request("GET", "/sources")[1]


def test_audit_of_the_demo_vault_is_clean(cfg: Settings) -> None:
    summary = completeness.build_audit(cfg)["summary"]
    assert summary["graph"] == {"documents": 7, "file_variants": 8}
    assert summary["original_files"] == 8
    assert summary["unique_original_sha256"] == 8
    assert summary["unregistered_paths"] == 0
    assert summary["registered_missing"] == 0
    assert summary["registered_sha_mismatch_paths"] == 0
    assert summary["integrity"] == "ok"
    assert summary["needs_review_cards"] == 3


def test_audit_finds_stray_missing_and_changed_files(cfg: Settings) -> None:
    folder = cfg.root / SOURCES
    (folder / "9999-stray.pdf").write_bytes(b"%PDF-1.4 stray")
    (folder / "0005-scan-reply.pdf").unlink()
    (folder / "0004-bank-letter.pdf").write_bytes(b"%PDF-1.4 altered")
    (folder / "ignored.png").write_bytes(b"not a document")
    audit = completeness.build_audit(cfg)
    assert [x["path"] for x in audit["unregistered"]] == [
        f"{SOURCES}/9999-stray.pdf"
    ]
    assert [x["path"] for x in audit["registered_missing"]] == [
        f"{SOURCES}/0005-scan-reply.pdf"
    ]
    assert [x["path"] for x in audit["sha_mismatch"]] == [
        f"{SOURCES}/0004-bank-letter.pdf"
    ]
    assert audit["summary"]["excluded_extensions"] == {".png": 1}


def test_audit_writes_only_under_the_dashboard_state_folder(
    cfg: Settings,
) -> None:
    before = {p for p in cfg.root.rglob("*") if p.is_file()}
    completeness.build_audit(cfg)
    created = {p for p in cfg.root.rglob("*") if p.is_file()} - before
    assert created == {cfg.audit_path, cfg.inventory_path}
    assert cfg.state in cfg.audit_path.parents


def test_api_and_original_download(cfg: Settings) -> None:
    (cfg.root / SOURCES / "9999-stray.pdf").write_bytes(b"%PDF-1.4 stray")
    completeness.build_audit(cfg)
    for client in serve(cfg):
        audit = client.get_json("/api/coverage")
        assert audit["summary"]["unregistered_paths"] == 1
        stray = audit["unregistered"][0]
        assert stray["key"] == completeness.path_key(stray["path"])
        sources = client.get_json("/api/sources")
        assert len(sources["files"]) == 9
        status, blob, headers = client.request(
            "GET", f"/original?key={stray['key']}"
        )
        assert (status, blob) == (200, b"%PDF-1.4 stray")
        assert headers["content-type"] == "application/pdf"
        # Only keys of inventoried files open; paths never do.
        assert client.request("GET", "/original?key=../../etc/passwd")[0] == 404
        assert client.request("GET", f"/original?key={stray['path']}")[0] == 404
        page = client.request("GET", "/coverage")[1].decode()
        assert "9999-stray.pdf" in page
        assert str(cfg.root) not in page
        listing = client.request("GET", "/sources?q=stray")[1].decode()
        assert "Найдено: 1" in listing


def test_inventory_entry_whose_file_vanished_is_404(cfg: Settings) -> None:
    stray = cfg.root / SOURCES / "9999-stray.pdf"
    stray.write_bytes(b"%PDF-1.4 stray")
    completeness.build_audit(cfg)
    stray.unlink()
    for client in serve(cfg):
        key = completeness.path_key(f"{SOURCES}/9999-stray.pdf")
        assert client.request("GET", f"/original?key={key}")[0] == 404


def test_sources_root_variable_moves_the_scan(
    cfg: Settings, tmp_path: Path, monkeypatch
) -> None:
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "only.pdf").write_bytes(b"%PDF-1.4")
    monkeypatch.setenv("GTA_SOURCES_ROOT", str(elsewhere))
    summary = completeness.build_audit(cfg)["summary"]
    assert summary["original_files"] == 1
    assert summary["unregistered_paths"] == 1
