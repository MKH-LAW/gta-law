"""Re-extract short or empty Markdown stubs from their original sources.

A vault Markdown file with an almost empty body may be a stub for a PDF or
Word original. For each such file this tool finds the original (by recorded
``source_path``, else by a unique file name), re-extracts it locally, and
records the evidence in ``<work>/recovery/short-file-recovery.json``. Sources
that are still unreadable are reported with status ``needs_ocr`` (the OCR
step reads them next); nothing is marked processed or submitted as empty
text, and no source is changed.
"""

from __future__ import annotations

import hashlib
import os
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

from . import status as st
from .config import ALLOWED_SUFFIXES, Config, from_env
from .full_queue import MIN_BODY_CHARS, export_markdown, front
from .local_source_extraction import convert_file
from .ocr_engine import atomic_json


def _all_sources(cfg: Config) -> list[Path]:
    root = cfg.require_sources()
    found: list[Path] = []
    for parent, _dirs, names in os.walk(root, followlinks=False):
        for name in names:
            p = Path(parent) / name
            if (
                p.suffix.lower() in ALLOWED_SUFFIXES
                and not name.startswith("~$")
                and not p.is_symlink()
            ):
                found.append(p)
    return found


def _locate(cfg: Config, source: str, everything: list[Path]) -> tuple[Path | None, int]:
    root = cfg.require_sources().resolve()
    prefix = cfg.logical_prefix + "/"
    if source.startswith(prefix):
        candidate = (root / source[len(prefix):]).resolve()
        if candidate.is_file() and candidate.is_relative_to(root):
            return candidate, 1
    name = unicodedata.normalize("NFC", Path(source).name).casefold()
    matches = [
        p for p in everything
        if unicodedata.normalize("NFC", p.name).casefold() == name
    ]
    return (matches[0], 1) if len(matches) == 1 else (None, len(matches))


def recover(cfg: Config) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for f in export_markdown(cfg.vault_root)["files"]:
        meta, body = front(f["text"])
        if len(body.strip()) < MIN_BODY_CHARS:
            entries.append(
                {
                    "markdown_path": f["path"],
                    "source_path": str(meta.get("source_path", "")),
                    "doc_id": str(meta.get("doc_id", "")),
                    "technical": f["path"].rsplit("/", 1)[-1].startswith("~$"),
                }
            )
    everything = _all_sources(cfg)
    for e in entries:
        if e["technical"]:
            e["status"] = st.UNSUPPORTED
            e["resolution"] = "office_lock_file"
            continue
        candidate, count = _locate(cfg, e["source_path"], everything)
        if candidate is None:
            e.update(status=st.FAILED, resolution="ambiguous_or_missing",
                     candidate_count=count)
            continue
        before = hashlib.sha256(candidate.read_bytes()).hexdigest()
        stamp = candidate.stat().st_mtime_ns
        result = convert_file(cfg, candidate)
        after = hashlib.sha256(candidate.read_bytes()).hexdigest()
        e.update(
            status=result["status"],
            resolution="resolved",
            warnings=result["warnings"],
            text_characters=len(result["text"].strip()),
            original_path=cfg.logical_prefix
            + "/"
            + candidate.relative_to(cfg.require_sources().resolve()).as_posix(),
            original_sha256=before,
            source_unchanged=before == after and stamp == candidate.stat().st_mtime_ns,
        )
    atomic_json(cfg.recovery_dir / "short-file-recovery.json", entries)
    return entries


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault")
    p.add_argument("--sources")
    p.add_argument("--work")
    a = p.parse_args(argv)
    results = recover(from_env(vault=a.vault, sources=a.sources, work=a.work))
    print(dict(Counter(e["status"] for e in results)))
    print("source_changed", sum(e.get("source_unchanged") is False for e in results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
