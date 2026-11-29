"""Read source files from a local tree and convert them to text.

Source files are read-only: this module never writes beside, renames or
deletes a source. Derived text and provenance go to the vault under
``wiki/extracted-sources``.

Conversion chain: MarkItDown (in a subprocess), then format fallbacks
(Poppler ``pdftotext`` for PDF, LibreOffice for ``.doc``/``.odt``, built-in
readers for ``.docx``/``.txt``). The result carries an honest status (see
``status.py``); only ``ok`` is a successful read. Nothing here uses the
network.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from . import status as st
from .config import (
    ALLOWED_SUFFIXES,
    IMAGE_SUFFIXES,
    Config,
    resolve_source,
)

MAX_SOURCE_BYTES = 100 * 1024 * 1024
MAX_DOCX_XML_BYTES = 50 * 1024 * 1024
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

CONVERT_CODE = r"""
import json, sys
try:
    from markitdown import MarkItDown
    text = MarkItDown(llm_client=None, docintel_endpoint=None).convert(
        sys.argv[1]).text_content
    print(json.dumps({'text': text or ''}))
except ImportError:
    print(json.dumps({'text': '', 'missing': True}))
except Exception as exc:
    print(json.dumps({'text': '', 'extract_error': type(exc).__name__}))
"""


def inventory(cfg: Config) -> list[dict[str, Any]]:
    """List allowed source files with size and mtime (no symlinks, no locks)."""
    root = cfg.require_sources()
    files: list[dict[str, Any]] = []
    for parent, dirs, names in os.walk(root, followlinks=False):
        dirs.sort()
        for name in sorted(names):
            path = Path(parent) / name
            if (
                name.startswith("~$")
                or path.suffix.lower() not in ALLOWED_SUFFIXES
                or path.is_symlink()
            ):
                continue
            info = path.stat()
            files.append(
                {
                    "path": cfg.logical_prefix
                    + "/"
                    + path.relative_to(root).as_posix(),
                    "bytes": info.st_size,
                    "mtime_ns": info.st_mtime_ns,
                }
            )
    return files


def fetch(cfg: Config, logical: str) -> tuple[dict[str, Any], bytes]:
    """Read one source with a size bound and a changed-during-read check."""
    path = resolve_source(cfg, logical)
    before = path.stat()
    if before.st_size > MAX_SOURCE_BYTES:
        raise ValueError("Source exceeds extraction size bound")
    content = path.read_bytes()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RuntimeError("Source changed during read")
    info = {
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": after.st_size,
        "mtime_ns": after.st_mtime_ns,
    }
    if len(content) != info["bytes"]:
        raise ValueError("Source integrity check failed")
    return info, content


def _run(cmd: list[str], timeout: int = 90) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # noqa: S603
        cmd, capture_output=True, timeout=timeout, check=False, shell=False
    )


def _attempt(method: str, outcome: str, text: str = "") -> dict[str, Any]:
    return {"method": method, "outcome": outcome, "text": text}


def _markitdown(cfg: Config, path: Path) -> dict[str, Any]:
    if not cfg.markitdown_python:
        return _attempt("markitdown", "missing")
    try:
        proc = subprocess.run(  # noqa: S603
            [cfg.markitdown_python, "-c", CONVERT_CODE, str(path)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        result = json.loads(proc.stdout)
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as err:
        return _attempt("markitdown", "error:" + type(err).__name__)
    if result.get("missing"):
        return _attempt("markitdown", "missing")
    if result.get("extract_error"):
        return _attempt("markitdown", "error:" + result["extract_error"])
    text = result.get("text", "")
    return _attempt("markitdown", "text" if text.strip() else "empty", text)


def _decode(data: bytes) -> tuple[str, list[str]]:
    try:
        return data.decode("utf-8-sig"), []
    except UnicodeDecodeError:
        return data.decode("cp1251", "replace"), ["encoding_guessed_cp1251"]


def _builtin_text(path: Path) -> dict[str, Any]:
    text, warnings = _decode(path.read_bytes())
    attempt = _attempt("builtin_text", "text" if text.strip() else "empty", text)
    attempt["warnings"] = warnings
    return attempt


def _builtin_docx(path: Path) -> dict[str, Any]:
    method = "builtin_docx_fallback"
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML_BYTES:
                return _attempt(method, "error:DocumentTooLarge")
            raw = archive.read("word/document.xml")
            names = archive.namelist()
    except (zipfile.BadZipFile, KeyError, OSError) as err:
        return _attempt(method, "error:" + type(err).__name__)
    if re.search(rb"<!DOCTYPE|<!ENTITY", raw[:4096], re.IGNORECASE):
        return _attempt(method, "error:DtdRefused")
    try:
        root = ET.fromstring(raw)  # noqa: S314 - DTD/entities refused above
    except ET.ParseError:
        return _attempt(method, "error:ParseError")
    paragraphs: list[str] = []
    for para in root.iter(f"{_W}p"):
        parts: list[str] = []
        for node in para.iter():
            if node.tag == f"{_W}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{_W}tab":
                parts.append("\t")
            elif node.tag in (f"{_W}br", f"{_W}cr"):
                parts.append("\n")
        paragraphs.append("".join(parts))
    text = "\n".join(paragraphs)
    attempt = _attempt(method, "text" if text.strip() else "empty", text)
    warnings = []
    if any(n.startswith("word/media/") for n in names):
        warnings.append("embedded_images_not_read")
    if any(re.match(r"word/(header|footer|footnotes|endnotes)\d*\.xml$", n)
           for n in names):
        warnings.append("headers_footers_notes_not_extracted")
    attempt["warnings"] = warnings
    return attempt


def _pdftotext(cfg: Config, path: Path) -> dict[str, Any]:
    method = "pdftotext_fallback"
    binary = cfg.binary("pdftotext")
    if binary is None:
        return _attempt(method, "missing")
    try:
        proc = _run([binary, "-enc", "UTF-8", "-layout", str(path), "-"])
    except (OSError, subprocess.TimeoutExpired) as err:
        return _attempt(method, "error:" + type(err).__name__)
    if proc.returncode != 0:
        return _attempt(method, "error:ExitCode" + str(proc.returncode))
    text = proc.stdout.decode("utf-8", "replace")
    return _attempt(method, "text" if text.strip() else "empty", text)


def _libreoffice(cfg: Config, path: Path, temp: Path) -> dict[str, Any]:
    method = "libreoffice_fallback"
    binary = cfg.binary("libreoffice")
    if binary is None:
        return _attempt(method, "missing")
    output = temp / "converted"
    output.mkdir(exist_ok=True)
    profile = (temp / "office-profile").as_uri()
    try:
        proc = _run(
            [
                binary,
                "-env:UserInstallation=" + profile,
                "--headless",
                "--convert-to",
                "txt:Text",
                "--outdir",
                str(output),
                str(path),
            ]
        )
    except (OSError, subprocess.TimeoutExpired) as err:
        return _attempt(method, "error:" + type(err).__name__)
    if proc.returncode != 0:
        return _attempt(method, "error:ExitCode" + str(proc.returncode))
    texts = sorted(output.glob("*.txt"))
    text = texts[0].read_text(errors="replace") if texts else ""
    return _attempt(method, "text" if text.strip() else "empty", text)


def _finalise(attempts: list[dict[str, Any]], suffix: str) -> dict[str, Any]:
    """Pick the best text and derive an honest status from all attempts."""
    with_text = [a for a in attempts if a["outcome"] == "text"]
    summary = [{"method": a["method"], "outcome": a["outcome"]} for a in attempts]
    if with_text:
        best = max(with_text, key=lambda a: len(a["text"].strip()))
        text = best["text"]
        warnings = list(best.get("warnings", [])) + st.assess_text(text)
        if best["method"] != "markitdown" and any(
            a["method"] == "markitdown" and a["outcome"].startswith("error:")
            for a in attempts
        ):
            # Visible in every record: the primary reader crashed and a
            # fallback produced the text (known: MarkItDown 0.1.9 on .docx).
            warnings.append("markitdown_error_fallback_used")
        demoted = any(w.startswith(st.DEMOTING) for w in warnings)
        return {
            "status": st.PARTIAL if demoted else st.OK,
            "text": text,
            "extraction_method": best["method"],
            "warnings": warnings,
            "attempts": summary,
        }
    outcomes = [a["outcome"] for a in attempts]
    if "empty" in outcomes:
        status = st.NEEDS_OCR if suffix == ".pdf" else st.EMPTY
    elif any(o.startswith("error:") for o in outcomes):
        status = st.FAILED
    elif "missing" in outcomes:
        status = st.CONVERTER_MISSING
    else:
        status = st.UNSUPPORTED
    return {
        "status": status,
        "text": "",
        "extraction_method": None,
        "warnings": [],
        "attempts": summary,
    }


def convert_file(cfg: Config, path: Path) -> dict[str, Any]:
    """Convert one local file to text with an explicit status."""
    suffix = path.suffix.lower()
    if path.name.startswith("~$"):
        return {
            "status": st.UNSUPPORTED,
            "text": "",
            "extraction_method": None,
            "warnings": ["office_lock_file"],
            "attempts": [],
        }
    if suffix in IMAGE_SUFFIXES:
        return {
            "status": st.NEEDS_OCR,
            "text": "",
            "extraction_method": None,
            "warnings": ["image_file_needs_ocr"],
            "attempts": [],
        }
    if suffix not in ALLOWED_SUFFIXES:
        return {
            "status": st.UNSUPPORTED,
            "text": "",
            "extraction_method": None,
            "warnings": ["no_extractor_for:" + (suffix or "no-extension")],
            "attempts": [],
        }
    attempts = [_markitdown(cfg, path)]
    first = attempts[0]
    if first["outcome"] == "text" and len(first["text"].strip()) >= st.MIN_TEXT_CHARS:
        return _finalise(attempts, suffix)
    # MarkItDown gave nothing usable; try the format-specific fallback.
    with tempfile.TemporaryDirectory(prefix="gta-extraction-") as temp:
        if suffix == ".pdf":
            attempts.append(_pdftotext(cfg, path))
        elif suffix in {".doc", ".odt"}:
            attempts.append(_libreoffice(cfg, path, Path(temp)))
        elif suffix == ".docx":
            attempts.append(_builtin_docx(path))
        elif suffix == ".txt":
            attempts.append(_builtin_text(path))
    return _finalise(attempts, suffix)


def extract_logical(cfg: Config, logical: str) -> dict[str, Any]:
    """Fetch (hash-checked) and convert one logical source path."""
    if Path(logical).name.startswith("~$"):
        # Office owner/lock files are not documents; never read their bytes.
        return convert_file(cfg, Path(logical))
    info, content = fetch(cfg, logical)
    suffix = Path(logical).suffix.lower()
    with tempfile.TemporaryDirectory(prefix="gta-extraction-") as temp:
        path = Path(temp) / ("source" + suffix)
        path.write_bytes(content)
        converted = convert_file(cfg, path)
    return {**info, **converted}


def source_id(logical: str) -> str:
    return hashlib.sha256(logical.encode()).hexdigest()[:24]


def derived_paths(cfg: Config, logical: str, sha256: str) -> tuple[Path, Path]:
    stem = source_id(logical) + "-" + sha256[:16]
    return cfg.extracted_dir / (stem + ".md"), cfg.extracted_dir / (stem + ".json")


def _atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, delete=False, encoding="utf-8"
    ) as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        temporary = Path(stream.name)
    temporary.replace(path)


def snapshot(cfg: Config, request: dict[str, Any]) -> list[dict[str, Any]]:
    """Refresh the inventory; extract the requested logical paths.

    The inventory only records path availability, not document identity or
    legal facts. Derived text is written only for status ``ok`` and never
    replaces an existing derivative. ``partial``/``needs_ocr``/``empty`` text
    is not written to the vault and is reported on the item instead.
    """
    files = inventory(cfg)
    _atomic_json(cfg.runtime_dir / "source-inventory.json", {"files": files})
    wanted = set(request.get("extract", []))
    for item in files:
        if item["path"] not in wanted:
            continue
        try:
            result = extract_logical(cfg, item["path"])
            if (item["bytes"], item["mtime_ns"]) != (
                result["bytes"],
                result["mtime_ns"],
            ):
                raise ValueError("Source changed since inventory")
            text = result.pop("text")
            item.update(result)
            if result["status"] == st.OK:
                item["text"] = text
                target, sidecar = derived_paths(cfg, item["path"], result["sha256"])
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(text, encoding="utf-8")
                    _atomic_json(
                        sidecar, {k: v for k, v in item.items() if k != "text"}
                    )
        except (OSError, ValueError, RuntimeError) as err:
            item.update(
                status=st.FAILED,
                extract_error=type(err).__name__,
                extract_error_detail="Local extraction requires review",
            )
    return files
