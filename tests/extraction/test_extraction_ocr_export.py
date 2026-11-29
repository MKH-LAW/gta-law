"""Reviewed OCR text is written to the vault only on an explicit attestation."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from extraction import ocr_export
from extraction.config import Config
from extraction.full_queue import connect
from extraction.local_source_extraction import derived_paths
from extraction.source_search import LocalSourceSearch

SHA = "ab" * 32
LOGICAL = "raw/sources/demo/scan.pdf"
RECORD = "OCR-abab:source:ocr:abab"
TEXT = "Fictional reply about a made-up hearing on 12 March 2030. " * 4


def prepare(cfg: Config, status: str = "queued", confidence: float = 90.0) -> None:
    """Fake the work folder that ocr_queue leaves behind (no OCR programs)."""
    ocr = cfg.work_root / "ocr"
    (ocr / SHA).mkdir(parents=True)
    pages = [{"page": 1, "text": TEXT, "confidence": confidence}]
    (ocr / SHA / "pages.json").write_text(json.dumps(pages), encoding="utf-8")
    (ocr / "state.json").write_text(
        json.dumps(
            {SHA: {"status": status, "pages": 1, "attempts": 1, "record_id": RECORD}}
        ),
        encoding="utf-8",
    )
    # The queue record that ocr_queue.enqueue leaves behind.
    c = connect(cfg.work_root)
    c.execute(
        "INSERT INTO records VALUES(?,?,?,?,?,?)",
        (
            RECORD,
            json.dumps({"metadata": {"source_path": LOGICAL}}),
            "h",
            "queued",
            None,
            None,
        ),
    )
    c.commit()


def test_export_writes_text_and_sidecar_and_search_finds_it(cfg: Config) -> None:
    prepare(cfg)
    path = ocr_export.export(cfg, SHA[:12], "A. Reviewer", note="dates re-read")
    assert path == derived_paths(cfg, LOGICAL, SHA)[0]
    assert "## Page 1" in path.read_text(encoding="utf-8")
    meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert meta["status"] == "ocr_reviewed"
    assert meta["reviewed_by"] == "A. Reviewer"
    assert meta["path"] == LOGICAL
    found = LocalSourceSearch(cfg).search("hearing 12 March 2030")
    assert found["evidence"], "the exported text must be searchable locally"


def test_export_requires_a_reviewer(cfg: Config) -> None:
    prepare(cfg)
    with pytest.raises(ocr_export.ExportError):
        ocr_export.export(cfg, SHA[:12], "  ")
    assert not cfg.extracted_dir.exists()


def test_export_never_overwrites(cfg: Config) -> None:
    prepare(cfg)
    ocr_export.export(cfg, SHA[:12], "A. Reviewer")
    with pytest.raises(ocr_export.ExportError):
        ocr_export.export(cfg, SHA[:12], "Someone Else")


def test_export_refuses_results_that_were_not_accepted(cfg: Config) -> None:
    prepare(cfg, status="needs_review")
    with pytest.raises(ocr_export.ExportError):
        ocr_export.export(cfg, SHA[:12], "A. Reviewer")


def test_export_refuses_a_short_prefix(cfg: Config) -> None:
    prepare(cfg)
    with pytest.raises(ocr_export.ExportError):
        ocr_export.export(cfg, SHA[:4], "A. Reviewer")


def test_cli_lists_without_text_and_refuses_without_reviewer(
    cfg: Config, capsys: pytest.CaptureFixture[str]
) -> None:
    prepare(cfg)
    base = ["--vault", str(cfg.vault_root), "--work", str(cfg.work_root)]
    assert ocr_export.main([*base, "--list"]) == 0
    listed = capsys.readouterr().out
    assert SHA in listed and "Fictional" not in listed
    assert ocr_export.main([*base, SHA[:12]]) == 1
    assert ocr_export.main([*base, SHA[:12], "--reviewed-by", "A. R."]) == 0
    assert Path(
        json.loads(capsys.readouterr().out.splitlines()[-1])["written"]
    ).is_file()
