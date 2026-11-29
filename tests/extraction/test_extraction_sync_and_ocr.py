"""Source sync, OCR queue and the rule that unreadable text is never queued."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest
from conftest import (
    LONG_TEXT,
    requires_ocr,
    requires_poppler,
    write_noise_png,
    write_pdf,
)

from extraction import ocr_engine, ocr_queue, recover_short, source_sync
from extraction.config import Config
from extraction.full_queue import connect

PREFIX = "raw/sources"


def queue_rows(cfg: Config) -> list[dict]:
    c = connect(cfg.work_root)
    return [dict(r) for r in c.execute("select id,status from records")]


# --- source sync -----------------------------------------------------------

def test_sync_queues_only_successful_reads(cfg: Config) -> None:
    root = cfg.sources_root
    (root / "good.txt").write_text(LONG_TEXT)
    (root / "short.txt").write_text("Too short.")
    (root / "blank.txt").write_text("")
    report = source_sync.sync(cfg)
    assert report["candidates"] == 3
    assert report["admitted"] == 1
    assert report["needs_text_review"] == 2
    rows = queue_rows(cfg)
    assert len(rows) == 1
    payload = json.loads(
        connect(cfg.work_root).execute("select payload from records").fetchone()[0]
    )
    assert "review:required" in payload["tags"]
    assert payload["metadata"]["source_path"] == f"{PREFIX}/good.txt"
    held = connect(cfg.work_root).execute(
        "select path,status from source_sync_files where status='needs_text_review'"
    ).fetchall()
    assert sorted(Path(r[0]).name for r in held) == ["blank.txt", "short.txt"]


def test_sync_is_incremental_and_picks_up_changes(cfg: Config) -> None:
    path = cfg.sources_root / "good.txt"
    path.write_text(LONG_TEXT)
    assert source_sync.sync(cfg)["admitted"] == 1
    again = source_sync.sync(cfg)
    assert again["candidates"] == 0
    path.write_text(LONG_TEXT + " An amended paragraph.")
    changed = source_sync.sync(cfg)
    assert changed["candidates"] == 1
    assert changed["admitted"] == 1
    assert len(queue_rows(cfg)) == 2  # old version kept; new hash is a new record


@requires_poppler
def test_sync_routes_text_less_pdf_to_ocr_not_queue(cfg: Config) -> None:
    write_pdf(cfg.sources_root / "scan.pdf", [""])
    report = source_sync.sync(cfg)
    assert report["admitted"] == 0
    assert report["needs_ocr"] == 1
    assert queue_rows(cfg) == []
    entries = json.loads((cfg.recovery_dir / "sync-needs-ocr.json").read_text())
    data = (cfg.sources_root / "scan.pdf").read_bytes()
    assert entries == [
        {
            "original_path": f"{PREFIX}/scan.pdf",
            "original_sha256": hashlib.sha256(data).hexdigest(),
            "status": "needs_ocr",
            "source_unchanged": True,
            "doc_id": "",
        }
    ]
    assert list(ocr_queue.candidates(cfg)) == [entries[0]["original_sha256"]]


def test_sync_bootstrap_baseline_does_not_extract(cfg: Config) -> None:
    (cfg.sources_root / "old.txt").write_text(LONG_TEXT)
    report = source_sync.sync(cfg, bootstrap_after_ns=2**62)
    assert report["baseline"] == 1
    assert report["admitted"] == 0


# --- recover_short ---------------------------------------------------------

def test_recover_short_finds_original_and_reports_status(cfg: Config) -> None:
    (cfg.sources_root / "Complaint.TXT").write_text(LONG_TEXT)
    (cfg.sources_root / "tiny.txt").write_text("hi")
    raw = cfg.vault_root / "raw"
    raw.mkdir()
    (raw / "a.md").write_text(f"---\nsource_path: {PREFIX}/Complaint.TXT\ndoc_id: DOC-2030-000001\n---\n.")
    (raw / "b.md").write_text("---\nsource_path: elsewhere/tiny.txt\n---\n.")
    (raw / "c.md").write_text("---\nsource_path: nowhere/missing.pdf\n---\n.")
    (raw / "~$d.md").write_text("---\nsource_path: x\n---\n.")
    entries = {e["markdown_path"]: e for e in recover_short.recover(cfg)}
    assert entries["raw/a.md"]["status"] == "ok"
    assert entries["raw/b.md"]["status"] == "partial"
    assert entries["raw/c.md"]["resolution"] == "ambiguous_or_missing"
    assert entries["raw/c.md"]["status"] == "failed"
    assert entries["raw/~$d.md"]["resolution"] == "office_lock_file"
    assert all("text" not in e for e in entries.values())
    assert entries["raw/a.md"]["source_unchanged"] is True


# --- OCR queue: pure rules -------------------------------------------------

def test_acceptance_rules_reject_garbage() -> None:
    assert not ocr_queue.acceptable([{"text": "Я" * 150, "confidence": 20}])
    assert not ocr_queue.acceptable([{"text": "", "confidence": 0}])
    assert not ocr_queue.acceptable([])
    assert not ocr_queue.acceptable([{"text": "short", "confidence": 99}])


def test_blank_page_does_not_hide_good_pages() -> None:
    pages = [
        {"text": "Судебное постановление " * 20, "confidence": 90},
        {"text": "", "confidence": 0},
    ]
    assert ocr_queue.acceptable(pages)
    pages.append({"text": "Мусор " * 10, "confidence": 30})
    assert not ocr_queue.acceptable(pages)


def test_source_format_selection() -> None:
    assert ocr_queue.source_extension([{"original_path": "/x.JPG"}]) == ".jpg"
    assert ocr_queue.source_extension([{"original_path": "/x.pdf"}]) == ".pdf"
    with pytest.raises(ValueError):
        ocr_queue.source_extension([{"original_path": "/x.zip"}])


def test_original_path_stays_inside_sources_root(cfg: Config) -> None:
    root = cfg.sources_root.resolve()
    assert ocr_queue.original_path(cfg, {"original_path": f"{PREFIX}/a.pdf"}) == root / "a.pdf"
    assert ocr_queue.original_path(cfg, {"original_path": "sub/a.pdf"}) == root / "sub" / "a.pdf"
    for bad in ("/etc/passwd", f"{PREFIX}/../../outside.pdf", "../outside.pdf"):
        with pytest.raises(ValueError):
            ocr_queue.original_path(cfg, {"original_path": bad})


def make_files_db() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.executescript(
        "CREATE TABLE records(id TEXT PRIMARY KEY,payload TEXT,hash TEXT,"
        "status TEXT,operation_id TEXT,error TEXT);"
        "CREATE TABLE files(path TEXT PRIMARY KEY,record_id TEXT,status TEXT);"
    )
    return c


def test_enqueue_repeat_preserves_operation_and_review() -> None:
    c = make_files_db()
    entries = [{"doc_id": "DOC-2030-000001", "original_path": "/s.pdf", "markdown_path": "raw/s.md"}]
    c.execute("INSERT INTO files VALUES('raw/s.md',NULL,'needs_ocr')")
    pages = [{"page": 1, "text": "Appeal 123", "confidence": 90}]
    rid = ocr_queue.enqueue(c, "a" * 64, entries, pages)
    c.execute("UPDATE records SET status='submitted',operation_id='existing'")
    assert ocr_queue.enqueue(c, "a" * 64, entries, pages) == rid
    row = c.execute("SELECT payload,status,operation_id FROM records").fetchone()
    assert row[1:] == ("submitted", "existing")
    payload = json.loads(row[0])
    assert "review:required" in payload["tags"]
    assert payload["metadata"]["classification"] == "ocr_unreviewed"
    assert not any(t.startswith("own_number:") for t in payload["tags"])
    assert c.execute("SELECT count(*) FROM records").fetchone()[0] == 1
    assert c.execute("SELECT status FROM files").fetchone()[0] == "ocr_mapped"


def test_conflicting_document_refs_are_not_merged() -> None:
    c = make_files_db()
    rid = ocr_queue.enqueue(
        c, "b" * 64,
        [
            {"doc_id": "DOC-2030-000001", "original_path": "/one.pdf"},
            {"doc_id": "DOC-2030-000002", "original_path": "/two.pdf"},
        ],
        [{"page": 1, "text": "text"}],
    )
    assert rid.startswith("OCR-")


def test_fetch_checks_recorded_hash(cfg: Config, tmp_path: Path) -> None:
    (cfg.sources_root / "a.pdf").write_bytes(b"%PDF fictional")
    entry = {"original_path": f"{PREFIX}/a.pdf", "original_sha256": "0" * 64}
    with pytest.raises(ValueError, match="hash changed"):
        ocr_queue.fetch(cfg, entry, tmp_path / "copy.pdf")
    good = hashlib.sha256(b"%PDF fictional").hexdigest()
    ocr_queue.fetch(cfg, {**entry, "original_sha256": good}, tmp_path / "copy.pdf")
    assert (tmp_path / "copy.pdf").read_bytes() == b"%PDF fictional"


def test_run_reports_missing_converter_before_touching_state(cfg: Config) -> None:
    missing = Config(
        vault_root=cfg.vault_root, sources_root=cfg.sources_root,
        work_root=cfg.work_root, markitdown_python=None,
        binaries={"tesseract": ""},
    )
    with pytest.raises(ocr_engine.ConverterMissingError):
        ocr_queue.run(missing)
    assert not (cfg.ocr_dir / "state.json").exists()


# --- OCR queue: end to end (needs Tesseract + Poppler) ---------------------

def recovery_entry(cfg: Config, name: str) -> str:
    data = (cfg.sources_root / name).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    cfg.recovery_dir.mkdir(parents=True, exist_ok=True)
    (cfg.recovery_dir / "list.json").write_text(
        json.dumps(
            [
                {
                    "original_path": f"{PREFIX}/{name}",
                    "original_sha256": sha,
                    "status": "needs_ocr",
                    "source_unchanged": True,
                    "doc_id": "",
                }
            ]
        )
    )
    return sha


def english(cfg: Config) -> Config:
    return Config(
        vault_root=cfg.vault_root, sources_root=cfg.sources_root,
        work_root=cfg.work_root, markitdown_python=None, ocr_languages="eng",
    )


@requires_ocr
def test_readable_scan_is_queued_as_unreviewed_ocr(cfg: Config) -> None:
    text = (
        "NOTICE OF HEARING. The fictional tribunal will meet on the first"
        " Monday to consider the invented application of Example Company."
        " Parties should bring all documents. This page is test data only."
    )
    write_pdf(cfg.sources_root / "scan.pdf", [text])
    sha = recovery_entry(cfg, "scan.pdf")
    state = ocr_queue.run(english(cfg))
    assert state[sha]["status"] == "queued"
    c = connect(cfg.work_root)
    payload = json.loads(c.execute("select payload from records").fetchone()[0])
    assert "review:required" in payload["tags"]
    assert payload["metadata"]["classification"] == "ocr_unreviewed"
    assert "NOTICE" in payload["content"].upper()
    # Restart is idempotent: nothing is redone or duplicated.
    again = ocr_queue.run(english(cfg))
    assert again[sha]["status"] == "queued"
    assert c.execute("select count(*) from records").fetchone()[0] == 1


@requires_ocr
def test_unreadable_scan_is_never_queued(cfg: Config) -> None:
    write_noise_png(cfg.sources_root / "noise.png")
    # .png is not in the extraction inventory but is a valid OCR source.
    sha = recovery_entry(cfg, "noise.png")
    state = ocr_queue.run(english(cfg))
    assert state[sha]["status"] == "needs_review"
    assert connect(cfg.work_root).execute("select count(*) from records").fetchone()[0] == 0


@requires_ocr
def test_layout_retry_runs_on_weak_pages_and_leaves_state_alone(cfg: Config) -> None:
    from extraction import ocr_retry_layout

    write_noise_png(cfg.sources_root / "noise.png")
    sha = recovery_entry(cfg, "noise.png")
    eng = english(cfg)
    ocr_queue.run(eng)
    before = json.loads((cfg.ocr_dir / "state.json").read_text())
    ocr_retry_layout.retry_weak_pages(eng)
    assert json.loads((cfg.ocr_dir / "state.json").read_text()) == before
    assert before[sha]["status"] == "needs_review"
    assert connect(cfg.work_root).execute("select count(*) from records").fetchone()[0] == 0
