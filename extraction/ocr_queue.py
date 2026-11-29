"""Restartable local OCR of read-only source copies; text enters the queue.

Candidates are sources a previous extraction found to be ``needs_ocr``
(recorded as JSON lists in ``<work>/recovery/``). Each source is copied to a
private work folder, hash-checked, rendered one page at a time at 300 dpi and
read with Tesseract. Completed pages are cached so a restart skips them.

OCR text is accepted for unreviewed search only with at least 100 characters
overall and a mean word confidence of at least 50 on each nontrivial page.
That is NOT legal or semantic validation: handwriting, dates and identifiers
may be wrong even at high confidence and must be checked against the page
image. Low-confidence results stay ``needs_review``; nothing is invented.
"""

from __future__ import annotations

import collections
import fcntl
import hashlib
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import ocr_engine
from .config import OCR_SUFFIXES, Config, from_env
from .full_queue import connect
from .records import digest, record

MIN_CHARS = 100
MIN_PAGE_CONFIDENCE = 50
MAX_ATTEMPTS = 3


def recovery_entries(cfg: Config) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if cfg.recovery_dir.is_dir():
        for path in sorted(cfg.recovery_dir.glob("*.json")):
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, list):
                items += value
    return items


def candidates(cfg: Config) -> dict[str, list[dict[str, Any]]]:
    """Unchanged ``needs_ocr`` sources, grouped by physical SHA-256."""
    groups: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for e in recovery_entries(cfg):
        if e.get("status") != "needs_ocr" or e.get("source_unchanged") is not True:
            continue
        groups[e["original_sha256"]].append(e)
    return groups


def original_path(cfg: Config, e: dict[str, Any]) -> Path:
    """Resolve a recorded original path inside the sources root only."""
    root = cfg.require_sources().resolve()
    raw = str(e["original_path"])
    prefix = cfg.logical_prefix + "/"
    path = Path(raw)
    if raw.startswith(prefix):
        path = root / raw[len(prefix):]
    elif not path.is_absolute():
        path = root / path
    path = path.resolve()
    if not path.is_relative_to(root):
        raise ValueError("Original path is outside the sources root")
    return path


def fetch(cfg: Config, e: dict[str, Any], dest: Path) -> None:
    """Copy the source to ``dest`` after checking its recorded SHA-256."""
    source = original_path(cfg, e)
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != e["original_sha256"]:
        raise ValueError("Source hash changed; needs review")
    dest.write_bytes(data)


def source_extension(entries: list[dict[str, Any]]) -> str:
    ext = Path(entries[0]["original_path"]).suffix.lower()
    if ext not in OCR_SUFFIXES:
        raise ValueError("Unsupported OCR source format")
    return ext


def acceptable(pages: list[dict[str, Any]]) -> bool:
    return (
        bool(pages)
        and sum(len(p["text"].strip()) for p in pages) >= MIN_CHARS
        and all(
            p["confidence"] >= MIN_PAGE_CONFIDENCE
            for p in pages
            if len(p["text"].strip()) >= 20
        )
    )


def enqueue(
    c: sqlite3.Connection,
    sha: str,
    entries: list[dict[str, Any]],
    pages: list[dict[str, Any]],
    report_path: str = "",
) -> str:
    """Add one deterministic, review-required OCR record to the queue."""
    text = "\n\n".join(
        "## Page " + str(p["page"]) + "\n\n" + p["text"].strip() for p in pages
    )
    refs: set[str] = set()
    for e in entries:
        refs.update(re.findall(r"DOC-\d{4}-\d{6}", e.get("doc_id", "")))
    # Never merge contradictory identities for identical physical bytes.
    doc = next(iter(refs)) if len(refs) == 1 else "OCR-" + sha[:24]
    item = record(
        doc,
        "source",
        text,
        {"review": "required"},
        {
            "source_sha256": sha,
            "source_path": entries[0]["original_path"],
            "source_aliases": json.dumps(
                [e.get("original_path") for e in entries], ensure_ascii=False
            ),
            "source_document_refs": json.dumps(sorted(refs)),
            "extraction_method": (
                "Tesseract rus+eng; PDF rendered at 300dpi;"
                " raster images at source resolution"
            ),
            "classification": "ocr_unreviewed",
            "ocr_limitations": (
                "Handwriting, dates and identifiers require visual source"
                " verification even when average confidence is high"
            ),
            "page_count": len(pages),
            "fallback_reason": "text extraction insufficient",
            "ocr_report": report_path,
        },
        [],
        ":ocr:" + sha[:20],
    )
    item.pop("observation_scopes", None)
    c.execute(
        "INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,?)",
        (
            item["document_id"],
            json.dumps(item, ensure_ascii=False),
            digest(item),
            "queued",
            None,
            None,
        ),
    )
    for e in entries:
        if e.get("markdown_path"):
            c.execute(
                "UPDATE files SET record_id=?,status='ocr_mapped'"
                " WHERE path=? AND record_id IS NULL",
                (item["document_id"], e["markdown_path"]),
            )
    c.commit()
    return item["document_id"]


def ocr_pages(cfg: Config, source: Path, ext: str, folder: Path) -> list[dict[str, Any]]:
    count = ocr_engine.page_count(cfg, source, ext)
    pages: list[dict[str, Any]] = []
    for n in range(1, count + 1):
        cache = folder / f"page-{n}.json"
        if cache.exists():
            pages.append(json.loads(cache.read_text()))
            continue
        prefix = folder / f"page-{n}"
        image = (
            ocr_engine.render_pdf_page(cfg, source, n, prefix)
            if ext == ".pdf"
            else source
        )
        text, conf = ocr_engine.run_tesseract(cfg, image, prefix)
        page = {"page": n, "text": text, "confidence": round(conf, 2)}
        ocr_engine.atomic_json(cache, page)
        pages.append(page)
        print("page complete", n, "/", count, flush=True)
    return pages


def run(cfg: Config) -> dict[str, Any]:
    """Process every candidate once; return the state table."""
    ocr_engine.require_binaries(cfg, ["tesseract", "pdfinfo", "pdftoppm"])
    ocr_engine.require_languages(cfg)
    root = cfg.ocr_dir
    root.mkdir(parents=True, exist_ok=True)
    lock = (root / "worker.lock").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    state_path = root / "state.json"
    state: dict[str, Any] = (
        json.loads(state_path.read_text()) if state_path.exists() else {}
    )
    engine = root / "engine.json"
    ocr_engine.atomic_json(engine, ocr_engine.engine_info(cfg))
    c = connect(cfg.work_root)
    retry = False
    for sha, entries in candidates(cfg).items():
        previous = state.get(sha, {})
        if (
            previous.get("status") in ["queued", "needs_review"]
            or previous.get("attempts", 0) >= MAX_ATTEMPTS
        ):
            continue
        folder = root / sha
        folder.mkdir(exist_ok=True)
        attempts = previous.get("attempts", 0) + 1
        try:
            ext = source_extension(entries)
            source = folder / ("source" + ext)
            if not source.exists():
                fetch(cfg, entries[0], source)
            if hashlib.sha256(source.read_bytes()).hexdigest() != sha:
                raise ValueError("Local copy hash mismatch")
            pages = ocr_pages(cfg, source, ext, folder)
            ocr_engine.atomic_json(folder / "pages.json", pages)
            if acceptable(pages):
                rid = enqueue(c, sha, entries, pages, str(folder / "pages.json"))
                state[sha] = {
                    "status": "queued",
                    "record_id": rid,
                    "pages": len(pages),
                    "attempts": attempts,
                }
            else:
                state[sha] = {
                    "status": "needs_review",
                    "reason": "insufficient text or low OCR confidence",
                    "pages": len(pages),
                    "attempts": attempts,
                }
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as err:
            final = attempts >= MAX_ATTEMPTS
            state[sha] = {
                "status": "needs_review" if final else "retry",
                "error_type": type(err).__name__,
                "error": str(err)[:500],
                "attempts": attempts,
            }
            retry = retry or not final
        ocr_engine.atomic_json(state_path, state)
        print(json.dumps(state[sha]), flush=True)
    summary = collections.Counter(e["status"] for e in state.values())
    print("OCR summary", dict(summary), flush=True)
    if retry:
        raise RuntimeError("Retryable OCR items remain")
    return state


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault")
    p.add_argument("--sources")
    p.add_argument("--work")
    a = p.parse_args(argv)
    run(from_env(vault=a.vault, sources=a.sources, work=a.work))
    return 0


if __name__ == "__main__":
    sys.exit(main())
