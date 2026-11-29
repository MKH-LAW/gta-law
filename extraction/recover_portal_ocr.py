#!/usr/bin/env python3
"""Recover a bounded set of portal-download scans with local OCR.

Government portals often deliver a decision as a PDF or photo with no text
layer. Given a manifest listing such files (folder, name, SHA-256, size), this
tool reads each source from the sources root, checks its hash, renders and
OCRs it locally, and writes a versioned Markdown derivative, a provenance
JSON, visual-review page renders and a new report. Originals and earlier
derivatives are never modified or overwritten.

It never assigns a legal identity or relationship. Every record queued with
``--enqueue`` is tagged ``review:required`` and is deduplicated by physical
source hash. Nothing here uses the network.

Manifest format (JSON)::

    {"results": [{"folder": "...", "name": "x.pdf", "source_sha256": "...",
                  "source_bytes": 123, "derived_markdown": "optional prior"}]}
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

from . import ocr_engine
from .config import Config, from_env
from .full_queue import connect
from .ocr_engine import atomic_json
from .records import digest, record

SOURCE_SUFFIXES = frozenset({".pdf", ".jpeg", ".jpg", ".png"})
PROTECTED = {"submitted", "prepared", "segmented", "review_hold", "ocr_unreadable_hold"}


def copy_new_render(source: Path, target: Path) -> None:
    """Create a new review artifact without replacing files or symlinks."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as original, target.open("xb") as output:
        shutil.copyfileobj(original, output)


def alphabet_counts(text: str) -> dict[str, int]:
    letters = [char for char in text if char.isalpha()]
    cyrillic = sum("Ѐ" <= char <= "ԯ" for char in letters)
    latin = sum(("A" <= char <= "Z") or ("a" <= char <= "z") for char in letters)
    return {"letters": len(letters), "cyrillic": cyrillic, "latin": latin}


def source_path(cfg: Config, item: dict[str, Any]) -> str:
    """Logical provenance: the manifest scope, never a guessed file system path."""
    return cfg.logical_prefix + "/" + item["folder"] + "/" + item["name"]


def fetch(cfg: Config, item: dict[str, Any]) -> tuple[dict[str, Any], bytes]:
    from .config import resolve_source

    logical = source_path(cfg, item)
    path = resolve_source(cfg, logical, suffixes=SOURCE_SUFFIXES)
    if not path.is_file():
        raise ValueError("source unavailable")
    before = path.stat()
    content = path.read_bytes()
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("source changed while being read")
    header = {
        "sha256": hashlib.sha256(content).hexdigest(),
        "bytes": after.st_size,
        "mtime_ns": after.st_mtime_ns,
    }
    if header["sha256"] != item["source_sha256"]:
        raise ValueError("source hash mismatch")
    if len(content) != item["source_bytes"]:
        raise ValueError("source byte count mismatch")
    return header, content


def normalized_image(cfg: Config, image: Path, temp: Path, page: int) -> Path:
    """Make a local review copy only; the original byte stream is untouched."""
    magick = ocr_engine.require_binaries(cfg, ["magick"])["magick"]
    output = temp / f"normalized-page-{page:03d}.png"
    subprocess.run(  # noqa: S603
        [
            magick, str(image), "-colorspace", "Gray", "-resize", "200%",
            "-contrast-stretch", "1%x1%", "-sharpen", "0x1", "-sharpen", "0x1",
            str(output),
        ],
        check=True,
        capture_output=True,
        timeout=180,
    )
    return output


def ocr_page(
    cfg: Config, source: Path, suffix: str, page: int, temp: Path,
    psm: int = 6, normalize: bool = False,
) -> tuple[dict[str, Any], Path]:
    prefix = temp / f"page-{page:03d}"
    image = source
    if suffix == ".pdf":
        image = ocr_engine.render_pdf_page(cfg, source, page, prefix)
    if normalize:
        image = normalized_image(cfg, image, temp, page)
    text, confidence = ocr_engine.run_tesseract(cfg, image, prefix, psm)
    counts = alphabet_counts(text)
    letters = max(1, counts["letters"])
    result = {
        "page": page,
        "text_characters": len(text.strip()),
        "confidence": round(confidence, 2),
        **counts,
        "cyrillic_ratio": round(counts["cyrillic"] / letters, 4),
        "latin_ratio": round(counts["latin"] / letters, 4),
        "text": text,
    }
    return result, image


def quality(pages: list[dict[str, Any]]) -> tuple[bool, list[str], dict[str, int]]:
    text = "\n".join(page["text"] for page in pages)
    counts = alphabet_counts(text)
    issues: list[str] = []
    if any(page["text_characters"] == 0 for page in pages):
        issues.append("page_without_text")
    if len(text.strip()) < 80:
        issues.append("insufficient_text")
    if counts["cyrillic"] < 20:
        issues.append("insufficient_cyrillic")
    if counts["cyrillic"] / max(1, counts["letters"]) < 0.10:
        issues.append("latin_or_non_cyrillic_anomaly")
    return not issues, issues, counts


def markdown(cfg: Config, item: dict[str, Any], pages: list[dict[str, Any]],
             psm: int, normalize: bool) -> str:
    lines = [
        "# Local OCR recovery", "", "- Review status: required",
        f"- Logical source: `{source_path(cfg, item)}`",
        f"- Source SHA-256: `{item['source_sha256']}`",
        f"- OCR: local Tesseract `{cfg.ocr_languages}`, 300 DPI, PSM {psm};"
        f" local normalization: {'yes' if normalize else 'no'}",
        "",
    ]
    for page in pages:
        lines += [f"## Page {page['page']}", "", page["text"].strip(), ""]
    return "\n".join(lines)


def existing_by_hash(connection) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = {}
    for row in connection.execute("SELECT id,payload,status,operation_id FROM records"):
        payload = json.loads(row[1])
        value = payload.get("metadata", {}).get("source_sha256")
        if value:
            found.setdefault(value, []).append(
                {"id": row[0], "status": row[2], "operation_id": row[3], "payload": payload}
            )
    return found


def _is_active(status: str | None, operation_id: str | None) -> bool:
    return status in PROTECTED or bool(operation_id and status != "completed")


def queue_verified(
    cfg: Config, connection, item: dict[str, Any], output: dict[str, Any],
    existing: dict[str, list[dict[str, Any]]], recovery_version: str,
    replace_existing_recovery: bool = False,
) -> dict[str, Any]:
    candidates = existing.get(item["source_sha256"], [])
    if any(_is_active(c.get("status"), c.get("operation_id")) for c in candidates):
        raise ValueError("Refusing to queue a source hash with an active or held record")
    valid = []
    for candidate in candidates:
        counts = alphabet_counts(candidate["payload"].get("content", ""))
        if counts["cyrillic"] >= 20 and counts["cyrillic"] / max(1, counts["letters"]) >= 0.10:
            valid.append(candidate["id"])
    replaceable = [
        c for c in candidates if c["payload"].get("metadata", {}).get("ocr_recovery_version")
    ]
    if valid and not (replace_existing_recovery and replaceable):
        return {"queue_status": "already_present_by_source_hash", "record_ids": valid}
    record_id = "OCR-" + item["source_sha256"][:24]
    body = output["markdown"].split("\n", 8)[-1]
    candidate = record(
        record_id, "source", body, {"review": "required"},
        {
            "source_sha256": item["source_sha256"],
            "source_bytes": item["source_bytes"],
            "source_path": source_path(cfg, item),
            "source_mtime_ns": output["source_mtime_ns"],
            "extraction_method": "local_tesseract_300dpi_psm" + str(output.get("psm", 6)),
            "ocr_derivative": output["derived_markdown"],
            "ocr_report": output["provenance"],
            "classification": "ocr_unreviewed",
            "ocr_limitations": "All legal reading remains human review required.",
            "page_count": len(output["pages"]),
            "ocr_recovery_version": recovery_version,
        },
        [], ":portal-ocr",
    )
    candidate.pop("observation_scopes", None)
    if replace_existing_recovery and replaceable:
        # One logical record per immutable source bytes: reprocess that ID.
        candidate["document_id"] = replaceable[0]["id"]
        candidate["update_mode"] = "replace"
    prior = connection.execute(
        "SELECT status,operation_id FROM records WHERE id=?", (candidate["document_id"],)
    ).fetchone()
    if prior and _is_active(prior[0], prior[1]):
        raise ValueError("Refusing to replace an active or held OCR record: " + prior[0])
    if prior and not replace_existing_recovery:
        return {"queue_status": "already_present_by_source_hash",
                "record_ids": [candidate["document_id"]]}
    if prior and prior[0] == "completed":
        candidate["update_mode"] = "replace"
    payload = json.dumps(candidate, ensure_ascii=False)
    if prior:
        connection.execute(
            "UPDATE records SET payload=?,hash=?,status='queued',operation_id=NULL,"
            "error=NULL WHERE id=?",
            (payload, digest(candidate), candidate["document_id"]),
        )
        state = "replacement_queued" if prior[0] == "completed" else "updated_queued"
    else:
        connection.execute(
            "INSERT INTO records VALUES(?,?,?,?,?,?)",
            (candidate["document_id"], payload, digest(candidate), "queued", None, None),
        )
        state = "queued"
    return {"queue_status": state, "record_ids": [candidate["document_id"]]}


def read_verified_derivative(cfg: Config, result: dict[str, Any],
                             expected: dict[str, Any]) -> str:
    """Admit only the exact derivative and logical source a report recorded."""
    relative = Path(result["derived_markdown"])
    wiki = (cfg.vault_root / "wiki").resolve()
    path = (cfg.vault_root / relative).resolve()
    if relative.is_absolute() or ".." in relative.parts or not path.is_relative_to(wiki):
        raise ValueError("Derivative is outside the vault wiki")
    text = path.read_text(encoding="utf-8")
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != result.get("derived_text_sha256"):
        raise ValueError("Verified derivative text hash is missing or changed")
    if (result.get("logical_source_path") != source_path(cfg, expected)
            or result.get("source_bytes") != expected["source_bytes"]):
        raise ValueError("Verified report source provenance differs from input manifest")
    return text


def process_source(cfg: Config, item: dict[str, Any], args: argparse.Namespace,
                   engine: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {
        "folder": item["folder"], "name": item["name"],
        "logical_source_path": source_path(cfg, item),
        "source_sha256": item["source_sha256"], "source_bytes": item["source_bytes"],
        "status": "blocked", "review": "required", "psm": args.psm,
    }
    header, content = fetch(cfg, item)
    result["source_mtime_ns"] = header["mtime_ns"]
    suffix = Path(item["name"]).suffix.lower()
    with tempfile.TemporaryDirectory(prefix="portal-ocr-") as temporary:
        temp = Path(temporary)
        source = temp / ("source" + suffix)
        source.write_bytes(content)
        expected = ocr_engine.page_count(cfg, source, suffix)
        pages = [
            ocr_page(cfg, source, suffix, n, temp, args.psm, args.normalize)[0]
            for n in range(1, expected + 1)
        ]
    passed, issues, counts = quality(pages)
    result.update(
        pages_expected=expected, pages_processed=len(pages),
        pages=[{k: v for k, v in p.items() if k != "text"} for p in pages],
        text_characters=sum(p["text_characters"] for p in pages), **counts,
        cyrillic_ratio=round(counts["cyrillic"] / max(1, counts["letters"]), 4),
        quality_issues=issues,
        status="ocr_needs_review" if passed else "ocr_unreadable_hold",
    )
    stem = item["source_sha256"][:24]
    if args.derivative_name_mode == "sha-logical":
        stem += "-" + hashlib.sha256(source_path(cfg, item).encode()).hexdigest()[:12]
    target = args.derivatives / (stem + ".md")
    provenance = args.derivatives / (stem + ".json")
    result["derived_markdown"] = target.relative_to(cfg.vault_root).as_posix()
    result["provenance"] = provenance.relative_to(cfg.vault_root).as_posix()
    full_text = markdown(cfg, item, pages, args.psm, args.normalize)
    result["markdown"] = full_text
    result["derived_text_sha256"] = hashlib.sha256(full_text.encode("utf-8")).hexdigest()
    data = {k: v for k, v in result.items() if k != "markdown"}
    data.update(
        engine=engine, render_dpi=300, psm=args.psm,
        local_preprocessing="2x_grayscale_autocontrast_sharpen" if args.normalize else "none",
        prior_derivative=item.get("derived_markdown"), prior_artifact_preserved=True,
    )
    if target.exists() or provenance.exists():
        raise ValueError("Refusing to overwrite an existing OCR derivative")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as stream:
        stream.write(full_text)
    atomic_json(provenance, data)
    return result


def visual_review(cfg: Config, results: list[dict[str, Any]],
                  selected: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    """Render first pages of a few results so a person can compare to the text."""
    visual: list[dict[str, Any]] = []
    passed = [row for row in results if row["status"] == "ocr_needs_review"]
    if not passed:
        return visual
    choices = [
        passed[0],
        min(passed, key=lambda row: min((p["confidence"] for p in row["pages"]), default=100)),
        passed[len(passed) // 2],
        passed[-1],
    ]
    seen: set[str] = set()
    for chosen in choices:
        if chosen["source_sha256"] in seen:
            continue
        seen.add(chosen["source_sha256"])
        try:
            item = next(r for r in selected if r["source_sha256"] == chosen["source_sha256"])
            header, content = fetch(cfg, item)
            with tempfile.TemporaryDirectory(prefix="portal-visual-") as temporary:
                temp = Path(temporary)
                suffix = Path(item["name"]).suffix.lower()
                source = temp / ("source" + suffix)
                source.write_bytes(content)
                _, image = ocr_page(cfg, source, suffix, 1, temp, args.psm, args.normalize)
                output = args.visual_review / (item["source_sha256"][:24] + "-page-001.png")
                copy_new_render(image, output)
            visual.append({
                "source_sha256": item["source_sha256"],
                "logical_source_path": source_path(cfg, item), "page": 1,
                "render": output.relative_to(cfg.vault_root).as_posix(),
                "source_mtime_ns": header["mtime_ns"],
            })
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            visual.append({"source_sha256": chosen["source_sha256"],
                           "status": "visual_review_blocked", "error_type": type(exc).__name__})
    return visual


def enqueue_results(cfg: Config, results: list[dict[str, Any]],
                    selected: list[dict[str, Any]], args: argparse.Namespace,
                    mode: str) -> dict[str, Any]:
    summary: dict[str, Any] = {"requested": True, "mode": mode, "queued": 0,
                               "existing": 0, "held": 0, "records": []}
    connection = connect(cfg.work_root)
    connection.execute("BEGIN IMMEDIATE")
    known = existing_by_hash(connection)
    by_hash = {s["source_sha256"]: s for s in selected}
    for result in results:
        if result.get("status") != "ocr_needs_review":
            summary["held"] += 1
            continue
        source = by_hash[result["source_sha256"]]
        if mode == "verified_report_only":
            result["markdown"] = read_verified_derivative(cfg, result, source)
        update = queue_verified(cfg, connection, source, result, known,
                                args.recovery_version, args.replace_existing_recovery)
        result.update(update)
        result.pop("markdown", None)
        summary["records"].append({"source_sha256": result["source_sha256"], **update})
        key = "existing" if update["queue_status"] == "already_present_by_source_hash" else "queued"
        summary[key] += 1
    connection.commit()
    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--vault")
    p.add_argument("--sources")
    p.add_argument("--work")
    p.add_argument("--input", type=Path, required=True, help="Manifest JSON (see above).")
    p.add_argument("--derivatives", type=Path, help="New output folder under the vault wiki.")
    p.add_argument("--report", type=Path, help="New report JSON path.")
    p.add_argument("--visual-review", type=Path)
    p.add_argument("--source-hash", action="append", default=[])
    p.add_argument("--logical-source", action="append", default=[],
                   help="Exact logical source path from the manifest.")
    p.add_argument("--derivative-name-mode", choices=("sha", "sha-logical"), default="sha")
    p.add_argument("--psm", type=int, default=6)
    p.add_argument("--normalize", action="store_true",
                   help="Local 2x grayscale/autocontrast/sharpen (needs ImageMagick).")
    p.add_argument("--recovery-version", default="v1")
    p.add_argument("--enqueue", action="store_true")
    p.add_argument("--enqueue-existing-report", action="store_true",
                   help="Queue verified results already in --report; do not OCR again.")
    p.add_argument("--replace-existing-recovery", action="store_true",
                   help="Idempotently replace completed OCR-recovery records for the same hash.")
    return p


def select_items(cfg: Config, manifest: dict[str, Any], args: argparse.Namespace):
    hashes, paths = set(args.source_hash), set(args.logical_source)
    selected = [
        i for i in manifest["results"]
        if (not hashes or i["source_sha256"] in hashes)
        and (not paths or source_path(cfg, i) in paths)
    ]
    if not selected:
        raise ValueError("no matching source records")
    if args.source_hash and not args.logical_source and len(selected) != len(hashes):
        raise ValueError("one or more requested source hashes are absent from the manifest")
    if args.logical_source and {source_path(cfg, i) for i in selected} != paths:
        raise ValueError("one or more requested logical sources are absent from the manifest")
    return selected


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = from_env(vault=args.vault, sources=args.sources, work=args.work)
    version = args.recovery_version
    wiki = cfg.vault_root / "wiki"
    args.derivatives = args.derivatives or wiki / "extracted-sources" / f"portal-ocr-{version}"
    args.report = args.report or wiki / f"portal-ocr-recovery-{version}.json"
    args.visual_review = args.visual_review or args.derivatives / "visual-review"
    if args.enqueue and args.enqueue_existing_report:
        raise ValueError("choose --enqueue or --enqueue-existing-report, not both")
    if not args.enqueue_existing_report and args.report.exists():
        raise ValueError("Refusing to overwrite an existing recovery report; choose a new version")
    manifest = json.loads(args.input.read_text(encoding="utf-8"))
    selected = select_items(cfg, manifest, args)
    if args.enqueue_existing_report:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        results = report.get("results", [])
        if {r.get("source_sha256") for r in results} != {s["source_sha256"] for s in selected}:
            raise ValueError("existing report scope does not exactly match requested scope")
        summary = enqueue_results(cfg, results, selected, args, "verified_report_only")
        report["completed_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
        report["queue"] = summary
        atomic_json(args.report, report)
        print(json.dumps({"counts": report.get("counts"), "queue": summary}, ensure_ascii=False))
        return 0
    ocr_engine.require_binaries(cfg, ["tesseract", "pdfinfo", "pdftoppm"])
    ocr_engine.require_languages(cfg)
    engine = ocr_engine.engine_info(cfg)
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    results: list[dict[str, Any]] = []
    for index, item in enumerate(selected, 1):
        try:
            result = process_source(cfg, item, args, engine)
            print(f"[{index}/{len(selected)}] {item['source_sha256'][:12]} {result['status']}", flush=True)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            result = {
                "folder": item["folder"], "name": item["name"],
                "logical_source_path": source_path(cfg, item),
                "source_sha256": item["source_sha256"], "source_bytes": item["source_bytes"],
                "status": "blocked", "review": "required", "psm": args.psm,
                "error_type": type(exc).__name__, "error": str(exc)[:500],
                "quality_issues": ["processing_failed"],
            }
            print(f"[{index}/{len(selected)}] {item['source_sha256'][:12]} blocked: {type(exc).__name__}", flush=True)
        results.append(result)
    visual = visual_review(cfg, results, selected, args)
    queue = {"requested": args.enqueue, "queued": 0, "existing": 0, "held": 0, "records": []}
    if args.enqueue:
        queue = enqueue_results(cfg, results, selected, args, "ocr_run")
    report = {
        "scope": "portal-download OCR recovery " + version,
        "created_at": started,
        "completed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "input_manifest": args.input.name,
        "prior_artifacts_preserved": True,
        "processing": {"local_only": True, "engine": engine, "render_dpi": 300, "psm": args.psm},
        "counts": dict(Counter(r["status"] for r in results)),
        "visual_review": visual,
        "queue": queue,
        "retry_configuration": {
            "derivative_name_mode": args.derivative_name_mode, "psm": args.psm,
            "local_preprocessing": "2x_grayscale_autocontrast_sharpen" if args.normalize else "none",
        },
        "results": [{k: v for k, v in r.items() if k != "markdown"} for r in results],
    }
    atomic_json(args.report, report)
    print(json.dumps({"counts": report["counts"], "queue": queue}, ensure_ascii=False))
    return 0 if not any(r["status"] == "blocked" for r in results) else 2


if __name__ == "__main__":
    sys.exit(main())
