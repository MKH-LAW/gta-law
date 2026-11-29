"""Save OCR text that a person has checked into the vault, so it is searchable.

``ocr_queue`` leaves accepted OCR text in the queue and in the OCR work folder
(``<work>/ocr/<sha256>/``). The local ``source_search`` reads only
``wiki/extracted-sources/``, so that text is not found there. This tool is the
deliberate step in between: after a person has compared the OCR text with the
page images, it writes the text to ``wiki/extracted-sources/`` as a derivative,
with a sidecar that records who reviewed it and when.

The tool cannot check the review. ``--reviewed-by`` is an attestation that is
stored as given; the text is still a machine reading, and names, dates, numbers
and amounts remain the reviewer's responsibility. Nothing is written without
``--reviewed-by``, nothing existing is overwritten, and the original and the
queue are never touched.

Usage::

    python3 -m extraction.ocr_export --list
    python3 -m extraction.ocr_export <sha256-or-prefix> --reviewed-by "A. B." \\
        [--note "dates re-read against page 2"]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from . import ocr_queue
from .config import Config, from_env
from .full_queue import connect
from .local_source_extraction import _atomic_json, derived_paths

METHOD = "Tesseract rus+eng; PDF rendered at 300dpi; reviewed by a person"


class ExportError(ValueError):
    """The export was refused; nothing was written."""


def _state(cfg: Config) -> dict[str, dict[str, Any]]:
    path = cfg.ocr_dir / "state.json"
    if not path.is_file():
        raise ExportError("No OCR state found; run extraction.ocr_queue first")
    return json.loads(path.read_text(encoding="utf-8"))


def exportable(cfg: Config) -> dict[str, dict[str, Any]]:
    """Accepted OCR results (status ``queued``) that have page files."""
    return {
        sha: info
        for sha, info in _state(cfg).items()
        if info.get("status") == "queued"
        and (cfg.ocr_dir / sha / "pages.json").is_file()
    }


def resolve(cfg: Config, prefix: str) -> str:
    """Full SHA-256 for a unique prefix of at least 8 characters."""
    if len(prefix) < 8:
        raise ExportError("Give at least 8 characters of the SHA-256")
    found = [s for s in exportable(cfg) if s.startswith(prefix.lower())]
    if not found:
        raise ExportError("No accepted OCR result matches that SHA-256")
    if len(found) > 1:
        raise ExportError("The SHA-256 prefix is ambiguous")
    return found[0]


def logical_path(cfg: Config, sha: str) -> str:
    """Logical source path recorded on the queue record for this result.

    The recovery lists are rewritten by every sync, so the queue record (which
    ``ocr_queue`` wrote once) is the stable place to read the path from.
    """
    record_id = _state(cfg).get(sha, {}).get("record_id")
    row = (
        connect(cfg.work_root)
        .execute("SELECT payload FROM records WHERE id=?", (record_id,))
        .fetchone()
    )
    path = json.loads(row[0]).get("metadata", {}).get("source_path") if row else None
    if not path:
        raise ExportError("The queue has no record with a source path for this hash")
    return str(path)


def describe(cfg: Config, sha: str) -> dict[str, Any]:
    """Facts for one result; no OCR text."""
    pages = json.loads((cfg.ocr_dir / sha / "pages.json").read_text("utf-8"))
    logical = logical_path(cfg, sha)
    return {
        "sha256": sha,
        "logical_path": logical,
        "pages": len(pages),
        "page_confidence": [p["confidence"] for p in pages],
        "exported": derived_paths(cfg, logical, sha)[0].exists(),
    }


def export(
    cfg: Config,
    prefix: str,
    reviewed_by: str,
    note: str = "",
    now: dt.datetime | None = None,
) -> Path:
    """Write the reviewed OCR text of one source; return the Markdown path."""
    reviewer = reviewed_by.strip()
    if not reviewer:
        raise ExportError("--reviewed-by is required: say who read the pages")
    sha = resolve(cfg, prefix)
    pages = json.loads((cfg.ocr_dir / sha / "pages.json").read_text("utf-8"))
    if not ocr_queue.acceptable(pages):
        raise ExportError("The OCR result does not pass the acceptance gate")
    logical = logical_path(cfg, sha)
    target, sidecar = derived_paths(cfg, logical, sha)
    if target.exists() or sidecar.exists():
        raise ExportError("A derivative already exists; it is never overwritten")
    stamp = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
    text = "\n\n".join(f"## Page {p['page']}\n\n{p['text'].strip()}" for p in pages)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text + "\n", encoding="utf-8")
    _atomic_json(
        sidecar,
        {
            "path": logical,
            "sha256": sha,
            "status": "ocr_reviewed",
            "extraction_method": METHOD,
            "page_count": len(pages),
            "page_confidence": [p["confidence"] for p in pages],
            "reviewed_by": reviewer,
            "reviewed_at": stamp,
            "review_note": note.strip(),
            "review_attestation": (
                "Stated by the reviewer; not verified by this tool. The text is"
                " a machine reading: dates, numbers, names and amounts must be"
                " checked against the original page."
            ),
        },
    )
    return target


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("sha256", nargs="?", help="SHA-256 (or 8+ character prefix)")
    p.add_argument("--list", action="store_true", help="list accepted OCR results")
    p.add_argument("--reviewed-by", default="", help="who compared text and pages")
    p.add_argument("--note", default="", help="what was checked")
    p.add_argument("--vault")
    p.add_argument("--sources")
    p.add_argument("--work")
    a = p.parse_args(argv)
    cfg: Config = from_env(vault=a.vault, sources=a.sources, work=a.work)
    try:
        if a.list or not a.sha256:
            for sha in exportable(cfg):
                print(json.dumps(describe(cfg, sha), ensure_ascii=False))
            return 0
        path = export(cfg, a.sha256, a.reviewed_by, a.note)
    except ExportError as err:
        print(f"refused: {err}", file=sys.stderr)
        return 1
    print(json.dumps({"written": str(path)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
