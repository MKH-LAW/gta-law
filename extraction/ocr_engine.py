"""Shared local OCR helpers: Poppler page rendering and Tesseract runs.

All binaries are looked up through ``Config.binary``; nothing is downloaded
and nothing uses the network. OCR output is machine text that a person must
check against the page image before relying on names, dates or numbers.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from .config import Config


class ConverterMissingError(RuntimeError):
    """A required external program or language model is not installed."""


def require_binaries(cfg: Config, names: list[str]) -> dict[str, str]:
    found: dict[str, str] = {}
    for name in names:
        path = cfg.binary(name)
        if path is None:
            raise ConverterMissingError(name + " not found")
        found[name] = path
    return found


def tesseract_languages(cfg: Config) -> set[str]:
    binary = require_binaries(cfg, ["tesseract"])["tesseract"]
    cmd = [binary]
    if cfg.tessdata_dir:
        cmd += ["--tessdata-dir", str(cfg.tessdata_dir)]
    cmd.append("--list-langs")
    out = subprocess.run(  # noqa: S603
        cmd, capture_output=True, text=True, timeout=30, check=False
    )
    return {
        line.strip()
        for line in out.stdout.splitlines()
        if line.strip() and not line.startswith("List of")
    }


def require_languages(cfg: Config) -> None:
    wanted = set(cfg.ocr_languages.split("+"))
    missing = wanted - tesseract_languages(cfg)
    if missing:
        raise ConverterMissingError(
            "Tesseract language data missing: " + ",".join(sorted(missing))
        )


def engine_info(cfg: Config) -> dict[str, Any]:
    """Engine version and language-model hash for the provenance record."""
    binary = require_binaries(cfg, ["tesseract"])["tesseract"]
    version = subprocess.run(  # noqa: S603
        [binary, "--version"], capture_output=True, text=True, timeout=30, check=False
    )
    text = (version.stdout or version.stderr).splitlines()
    info: dict[str, Any] = {
        "engine": text[0] if text else "tesseract",
        "languages": sorted(cfg.ocr_languages.split("+")),
    }
    if cfg.tessdata_dir:
        rus = cfg.tessdata_dir / "rus.traineddata"
        if rus.is_file():
            info["rus_traineddata_sha256"] = hashlib.sha256(rus.read_bytes()).hexdigest()
    return info


def page_count(cfg: Config, source: Path, suffix: str) -> int:
    if suffix != ".pdf":
        return 1
    binary = require_binaries(cfg, ["pdfinfo"])["pdfinfo"]
    out = subprocess.run(  # noqa: S603
        [binary, str(source)], capture_output=True, text=True, timeout=90, check=True
    ).stdout
    match = re.search(r"^Pages:\s+(\d+)", out, re.M)
    if not match:
        raise ValueError("PDF page count unavailable")
    return int(match[1])


def render_pdf_page(cfg: Config, source: Path, page: int, prefix: Path) -> Path:
    binary = require_binaries(cfg, ["pdftoppm"])["pdftoppm"]
    subprocess.run(  # noqa: S603
        [
            binary, "-f", str(page), "-l", str(page), "-singlefile",
            "-r", "300", "-png", str(source), str(prefix),
        ],
        check=True,
        capture_output=True,
        timeout=180,
    )
    return Path(str(prefix) + ".png")


def run_tesseract(
    cfg: Config, image: Path, prefix: Path, psm: int | None = None
) -> tuple[str, float]:
    """OCR one image; return text and word-length-weighted mean confidence."""
    binary = require_binaries(cfg, ["tesseract"])["tesseract"]
    cmd = [binary, str(image), str(prefix)]
    if cfg.tessdata_dir:
        cmd += ["--tessdata-dir", str(cfg.tessdata_dir)]
    cmd += ["-l", cfg.ocr_languages]
    if psm is not None:
        cmd += ["--psm", str(psm)]
    cmd += ["-c", "tessedit_create_txt=1", "-c", "tessedit_create_tsv=1"]
    subprocess.run(  # noqa: S603
        cmd,
        check=True,
        capture_output=True,
        timeout=240,
        env=dict(os.environ, OMP_THREAD_LIMIT="2"),
    )
    text = prefix.with_suffix(".txt").read_text(encoding="utf-8", errors="replace")
    return text, weighted_confidence(prefix.with_suffix(".tsv"))


def weighted_confidence(tsv: Path) -> float:
    words: list[tuple[str, float]] = []
    with tsv.open(encoding="utf-8", errors="replace") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            value = (row.get("text") or "").strip()
            if not value:
                continue
            try:
                conf = float(row.get("conf") or -1)
            except ValueError:
                continue
            if conf >= 0:
                words.append((value, conf))
    weight = sum(len(w) for w, _ in words)
    if not weight:
        return 0.0
    return sum(len(w) * c for w, c in words) / weight


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
