"""Portal-download OCR recovery: safety rules (fictional fixtures)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest
from conftest import requires_ocr, write_noise_png, write_pdf

from extraction import recover_portal_ocr as rec
from extraction.config import Config
from extraction.full_queue import connect

PREFIX = "raw/sources"
CYRILLIC = "Вымышленное решение по придуманному заявлению. " * 4


def item(cfg: Config, name="x.pdf", folder="portal", data=b"%PDF fictional") -> dict:
    target = cfg.sources_root / folder / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return {
        "folder": folder, "name": name,
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "source_bytes": len(data), "derived_markdown": "wiki/old/broken.md",
    }


def page(n: int, text: str, confidence: float = 90.0) -> dict:
    counts = rec.alphabet_counts(text)
    return {"page": n, "text": text, "text_characters": len(text.strip()),
            "confidence": confidence, **counts}


def test_source_path_is_logical_provenance(cfg: Config) -> None:
    assert rec.source_path(cfg, {"folder": "a", "name": "b.pdf"}) == f"{PREFIX}/a/b.pdf"


def test_fetch_checks_hash_size_and_path(cfg: Config) -> None:
    good = item(cfg)
    header, content = rec.fetch(cfg, good)
    assert header["sha256"] == good["source_sha256"] and content == b"%PDF fictional"
    with pytest.raises(ValueError, match="hash mismatch"):
        rec.fetch(cfg, {**good, "source_sha256": "0" * 64})
    with pytest.raises(ValueError, match="byte count"):
        rec.fetch(cfg, {**good, "source_bytes": 3})
    with pytest.raises(ValueError):
        rec.fetch(cfg, {**good, "folder": "..", "name": "x.pdf"})
    with pytest.raises(ValueError):
        rec.fetch(cfg, {**good, "name": "x.docx"})


def test_quality_gate_rejects_blank_latin_and_short_text() -> None:
    ok, issues, _ = rec.quality([page(1, CYRILLIC)])
    assert ok and issues == []
    ok, issues, _ = rec.quality([page(1, CYRILLIC), page(2, "")])
    assert not ok and "page_without_text" in issues
    ok, issues, _ = rec.quality([page(1, "Only latin text here, quite a lot of it " * 5)])
    assert not ok and "latin_or_non_cyrillic_anomaly" in issues
    ok, issues, _ = rec.quality([page(1, "Коротко")])
    assert not ok and "insufficient_text" in issues


def test_review_render_never_replaces_a_file(tmp_path: Path) -> None:
    source = tmp_path / "a.png"
    source.write_bytes(b"png")
    target = tmp_path / "out" / "a.png"
    rec.copy_new_render(source, target)
    with pytest.raises(FileExistsError):
        rec.copy_new_render(source, target)


def result_for(source: dict, derived: str, text_hash: str) -> dict:
    return {
        "derived_markdown": derived, "derived_text_sha256": text_hash,
        "logical_source_path": f"{PREFIX}/{source['folder']}/{source['name']}",
        "source_bytes": source["source_bytes"],
    }


def test_only_verified_derivatives_are_admitted(cfg: Config) -> None:
    source = item(cfg)
    derived = cfg.vault_root / "wiki" / "d" / "x.md"
    derived.parent.mkdir(parents=True)
    derived.write_text("OCR text", encoding="utf-8")
    h = hashlib.sha256(b"OCR text").hexdigest()
    ok = result_for(source, "wiki/d/x.md", h)
    assert rec.read_verified_derivative(cfg, ok, source) == "OCR text"
    for bad in (
        {**ok, "derived_text_sha256": "0" * 64},
        {**ok, "derived_markdown": "../escape.md"},
        {**ok, "derived_markdown": "raw/elsewhere.md"},
        {**ok, "logical_source_path": f"{PREFIX}/other/x.pdf"},
        {**ok, "source_bytes": 1},
    ):
        with pytest.raises(ValueError):
            rec.read_verified_derivative(cfg, bad, source)


def output_for(text: str = CYRILLIC) -> dict:
    return {
        "markdown": "h1\nh2\nh3\nh4\nh5\nh6\nh7\nh8\n" + text,
        "source_mtime_ns": 1, "psm": 6, "derived_markdown": "wiki/d/x.md",
        "provenance": "wiki/d/x.json", "pages": [{}],
    }


def test_queue_verified_is_review_required_and_idempotent(cfg: Config) -> None:
    source = item(cfg)
    c = connect(cfg.work_root)
    first = rec.queue_verified(cfg, c, source, output_for(), {}, "v1")
    assert first["queue_status"] == "queued"
    row = c.execute("select payload from records").fetchone()
    payload = json.loads(row[0])
    assert "review:required" in payload["tags"]
    assert payload["metadata"]["classification"] == "ocr_unreviewed"
    known = rec.existing_by_hash(c)
    again = rec.queue_verified(cfg, c, source, output_for(), known, "v1")
    assert again["queue_status"] == "already_present_by_source_hash"
    assert c.execute("select count(*) from records").fetchone()[0] == 1


def test_queue_verified_refuses_active_or_held_records(cfg: Config) -> None:
    source = item(cfg)
    c = connect(cfg.work_root)
    rec.queue_verified(cfg, c, source, output_for(), {}, "v1")
    for status in ("submitted", "review_hold", "segmented"):
        c.execute("update records set status=?", (status,))
        with pytest.raises(ValueError, match="active or held"):
            rec.queue_verified(cfg, c, source, output_for(), rec.existing_by_hash(c), "v1")


def test_completed_recovery_is_replaced_only_on_request(cfg: Config) -> None:
    source = item(cfg)
    c = connect(cfg.work_root)
    rec.queue_verified(cfg, c, source, output_for("Старый текст"), {}, "v1")
    c.execute("update records set status='completed'")
    known = rec.existing_by_hash(c)
    again = rec.queue_verified(cfg, c, source, output_for(), known, "v2")
    assert again["queue_status"] == "already_present_by_source_hash"
    replaced = rec.queue_verified(cfg, c, source, output_for(), known, "v2", True)
    assert replaced["queue_status"] == "replacement_queued"
    payload = json.loads(c.execute("select payload from records").fetchone()[0])
    assert payload["update_mode"] == "replace"
    assert c.execute("select count(*) from records").fetchone()[0] == 1


def test_parser_requires_a_manifest_and_defaults_to_no_enqueue() -> None:
    parser = rec.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])
    args = parser.parse_args(["--input", "m.json"])
    assert args.enqueue is False and args.normalize is False


@requires_ocr
def test_run_blocks_unreadable_scan_and_refuses_to_reuse_report(
    cfg: Config, monkeypatch, tmp_path: Path
) -> None:
    (cfg.sources_root / "portal").mkdir(exist_ok=True)
    write_noise_png(cfg.sources_root / "portal" / "noise.png")
    data = (cfg.sources_root / "portal" / "noise.png").read_bytes()
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"results": [{
        "folder": "portal", "name": "noise.png",
        "source_sha256": hashlib.sha256(data).hexdigest(), "source_bytes": len(data),
    }]}))
    monkeypatch.setenv("GTA_VAULT_ROOT", str(cfg.vault_root))
    monkeypatch.setenv("GTA_SOURCES_ROOT", str(cfg.sources_root))
    monkeypatch.setenv("GTA_OCR_LANGUAGES", "eng")
    args = ["--input", str(manifest), "--recovery-version", "t1", "--enqueue"]
    assert rec.main(args) == 0
    report = json.loads((cfg.vault_root / "wiki" / "portal-ocr-recovery-t1.json").read_text())
    assert report["counts"] == {"ocr_unreadable_hold": 1}
    assert report["queue"]["queued"] == 0 and report["queue"]["held"] == 1
    c = sqlite3.connect(cfg.work_root / "full-queue.sqlite")
    assert c.execute("select count(*) from records").fetchone()[0] == 0
    with pytest.raises(ValueError, match="Refusing to overwrite"):
        rec.main(args)


@requires_ocr
def test_readable_english_page_still_fails_the_cyrillic_gate(
    cfg: Config, monkeypatch, tmp_path: Path
) -> None:
    """The gate is for Russian-language documents; foreign text is held."""
    pdf = write_pdf(cfg.sources_root / "portal" / "en.pdf",
                    ["This fictional notice is written in English only. " * 3])
    data = pdf.read_bytes()
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps({"results": [{
        "folder": "portal", "name": "en.pdf",
        "source_sha256": hashlib.sha256(data).hexdigest(), "source_bytes": len(data),
    }]}))
    monkeypatch.setenv("GTA_VAULT_ROOT", str(cfg.vault_root))
    monkeypatch.setenv("GTA_SOURCES_ROOT", str(cfg.sources_root))
    monkeypatch.setenv("GTA_OCR_LANGUAGES", "eng")
    assert rec.main(["--input", str(manifest), "--recovery-version", "t2"]) == 0
    report = json.loads((cfg.vault_root / "wiki" / "portal-ocr-recovery-t2.json").read_text())
    assert report["counts"] == {"ocr_unreadable_hold": 1}
    assert "latin_or_non_cyrillic_anomaly" in report["results"][0]["quality_issues"]
