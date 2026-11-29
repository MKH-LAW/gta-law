"""Completeness audit: registered files versus the files on disk.

The audit compares three things and never edits any of them:

* the original files found under the sources root (``GTA_SOURCES_ROOT``,
  default ``raw/sources``), hashed with SHA-256;
* the file registry as it is in the graph (``file_variants``);
* the number of cards.

It answers "which files are not registered?", "which registered files are
missing?" and "which files changed since registration?". Passing it does not
prove that the legal record is complete. Results are written under the
dashboard state folder; the graph and the vault are not touched.
"""

from __future__ import annotations

import collections
import hashlib
import html
import os
import re
import sqlite3
import unicodedata
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from dashboard import settings, vault_runtime
import build_court_graph_registry as graph  # noqa: E402
import vault_config  # noqa: E402

SUFFIXES = {".pdf", ".doc", ".docx", ".odt", ".txt", ".xls", ".xlsx"}
HEX = re.compile(r"[0-9a-fA-F]{8,64}")
PAGE_SIZE = 100


def norm(path: str) -> str:
    return unicodedata.normalize("NFC", path.strip().strip("`"))


def path_key(path: str) -> str:
    """Opaque key of a path; the page never puts paths into URLs."""
    return hashlib.sha256(path.encode("utf-8")).hexdigest()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_originals(root: Path) -> dict[str, Any]:
    """Hash every original of a supported format under the sources root."""
    base = vault_config.sources_root(root)
    files: list[dict[str, Any]] = []
    excluded: collections.Counter[str] = collections.Counter()
    errors: list[dict[str, str]] = []
    for parent, dirs, names in os.walk(base, followlinks=False):
        dirs.sort()
        for name in sorted(names):
            path = Path(parent) / name
            suffix = path.suffix.lower()
            if path.is_symlink():
                excluded["symlink"] += 1
                continue
            if name.startswith("~$") or suffix not in SUFFIXES:
                excluded[suffix or "(none)"] += 1
                continue
            rel = path.relative_to(base).as_posix()
            logical = f"{vault_config.SOURCES_PREFIX}/{rel}"
            try:
                before = path.stat()
                digest = _sha256(path)
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (
                    after.st_size,
                    after.st_mtime_ns,
                ):
                    raise RuntimeError("changed while reading")
                files.append(
                    {"path": logical, "sha256": digest, "bytes": after.st_size}
                )
            except (OSError, RuntimeError):
                errors.append({"path": logical, "error": "unreadable"})
    return {"files": files, "excluded": dict(excluded), "errors": errors}


def registry_hashes(root: Path) -> dict[str, list[str]]:
    """SHA prefixes written in the file registries, by variant id.

    The graph does not keep the hash column, so the registries themselves
    (file-variant index, file-lookup index) are read with the parsers of
    ``tools/build_court_graph_registry.py``.
    """
    variants, _ = graph.parse_file_variant_index(root / graph.FILE_VARIANT_INDEX)
    lookup = graph.parse_file_lookup_index(root / graph.FILE_LOOKUP_INDEX)
    hashes: dict[str, list[str]] = {}
    for variant_id, row in {**variants, **lookup}.items():
        cells = [
            graph.clean_cell(c)
            for c in graph.split_markdown_row(row.get("raw_note", ""))
        ]
        hashes[variant_id] = [c.lower() for c in cells if HEX.fullmatch(c)]
    return hashes


def registered_variants(
    root: Path, db_path: Path
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Graph totals and registered files with their recorded SHA prefixes."""
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as con:
        rows = con.execute(
            "SELECT variant_id, document_id, source_path FROM file_variants"
        ).fetchall()
        cards = con.execute("SELECT count(*) FROM documents").fetchone()[0]
        review = con.execute(
            "SELECT count(*) FROM documents WHERE needs_review = 1"
        ).fetchone()[0]
        integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    hashes = registry_hashes(root)
    variants = [
        {
            "variant_id": variant_id,
            "document_id": document_id,
            "path": norm(source_path or ""),
            "sha_prefixes": hashes.get(variant_id, []),
        }
        for variant_id, document_id, source_path in rows
    ]
    totals = {"cards": cards, "review": review, "integrity": integrity}
    return totals, variants


def build_audit(cfg: "settings.Settings") -> dict[str, Any]:
    """Compute the audit and write it under the dashboard state folder."""
    scan = scan_originals(cfg.root)
    totals, variants = registered_variants(cfg.root, cfg.db_path)
    on_disk = {norm(f["path"]).casefold(): f for f in scan["files"]}
    registered: dict[str, list[dict[str, Any]]] = {}
    for variant in variants:
        if variant["path"]:
            registered.setdefault(variant["path"].casefold(), []).append(
                variant
            )
    unregistered = [
        f for key, f in on_disk.items() if key not in registered
    ]
    sha_mismatch = []
    missing = []
    for key, rows in registered.items():
        if not key.startswith(vault_config.SOURCES_PREFIX):
            continue  # outside the sources root: not part of this audit
        found = on_disk.get(key)
        if found is None:
            missing.append(
                {"path": rows[0]["path"], "bytes": 0, "missing": True}
            )
            continue
        prefixes = {p for r in rows for p in r["sha_prefixes"]}
        if prefixes and not any(
            found["sha256"].startswith(p) for p in prefixes
        ):
            sha_mismatch.append(found)
    summary = {
        "checked_at": vault_runtime.now(),
        "graph": {"documents": totals["cards"], "file_variants": len(variants)},
        "canonical_files": len(vault_runtime.manifest(cfg.root)),
        "integrity": totals["integrity"],
        "needs_review_cards": totals["review"],
        "original_files": len(scan["files"]),
        "unique_original_sha256": len({f["sha256"] for f in scan["files"]}),
        "original_bytes": sum(f["bytes"] for f in scan["files"]),
        "by_extension": dict(
            collections.Counter(
                Path(f["path"]).suffix.lower() for f in scan["files"]
            )
        ),
        "unregistered_paths": len(unregistered),
        "registered_missing": len(missing),
        "registered_sha_mismatch_paths": len(sha_mismatch),
        "source_read_errors": len(scan["errors"]),
        "excluded_extensions": scan["excluded"],
    }
    audit = {
        "summary": summary,
        "unregistered": unregistered,
        "registered_missing": missing,
        "sha_mismatch": sha_mismatch,
        "remote_errors": scan["errors"],
    }
    vault_runtime.write_json(cfg.audit_path, audit)
    vault_runtime.write_json(
        cfg.inventory_path,
        {"checked_at": summary["checked_at"], "files": scan["files"]},
    )
    return audit


def read_audit(cfg: "settings.Settings") -> dict[str, Any] | None:
    return vault_runtime.read_json(cfg.audit_path)


def read_inventory(cfg: "settings.Settings") -> dict[str, Any] | None:
    return vault_runtime.read_json(cfg.inventory_path)


def with_keys(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [dict(row, key=path_key(row["path"])) for row in rows]


def source_by_key(
    cfg: "settings.Settings", key: str
) -> dict[str, Any] | None:
    inventory = read_inventory(cfg) or {"files": []}
    return next(
        (x for x in inventory["files"] if path_key(x["path"]) == key), None
    )


NOT_BUILT = (
    "Аудит ещё не построен. Выполните: python3 -m dashboard --audit"
)
STYLE = '<link rel="stylesheet" href="/panels.css">'


def _page(title: str, body: str) -> bytes:
    return (
        '<!doctype html><html lang="ru"><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title>{STYLE}"
        f'<body class="source-page">{body}</body></html>'
    ).encode("utf-8")


def coverage_page(cfg: "settings.Settings") -> bytes:
    audit = read_audit(cfg)
    if audit is None:
        return _page(
            "Полнота базы",
            '<a href="/">← Дашборд</a><h1>Контроль полноты базы</h1><p>'
            + html.escape(NOT_BUILT)
            + "</p>",
        )
    s = audit["summary"]
    esc = html.escape
    sections = []
    titles = [
        ("unregistered", "Оригиналы без записи в файловом реестре"),
        ("registered_missing", "Зарегистрированы, но файла нет на диске"),
        ("sha_mismatch", "Содержимое отличается от зарегистрированного SHA"),
    ]
    for key, title in titles:
        rows = audit[key]
        items = "".join(
            "<li>"
            + (
                f'<a href="/original?key={path_key(x["path"])}">'
                if not x.get("missing")
                else ""
            )
            + f'<code>{esc(x["path"])}</code>'
            + ("</a>" if not x.get("missing") else "")
            + "</li>"
            for x in rows
        )
        sections.append(
            f"<details><summary>{esc(title)} ({len(rows)})</summary>"
            f"<ul>{items}</ul></details>"
        )
    body = (
        '<a href="/">← Дашборд</a><h1>Контроль полноты базы</h1>'
        '<p><a href="/sources">Каталог всех просканированных оригиналов</a>'
        f'</p><p>Проверено: {esc(s["checked_at"])}</p>'
        f'<p>Карточек: {s["graph"]["documents"]}. Исходных файлов основных '
        f'форматов: {s["original_files"]}. Различных SHA-256: '
        f'{s["unique_original_sha256"]}.</p>'
        "<p>Область сканирования: папка оригиналов (GTA_SOURCES_ROOT или "
        "raw/sources). Форматы: PDF, DOC, DOCX, ODT, TXT, XLS, XLSX. "
        "Изображения, архивы, подписи и другие форматы не входят в это "
        "число. Совпадение SHA не доказывает правовую идентичность разных "
        "редакций.</p>"
        f'<p>Карточек с флагом проверки: {s["needs_review_cards"]}. Очереди '
        "ниже не меняют сроки или статусы дел; наличие извлечённого текста "
        "не заменяет проверку карточки по оригиналу. Это проверка файлов, "
        "а не подтверждение полноты юридического учёта.</p>"
        + "".join(sections)
    )
    return _page("Полнота базы", body)


def sources_page(
    cfg: "settings.Settings", params: dict[str, list[str]]
) -> bytes:
    inventory = read_inventory(cfg)
    if inventory is None:
        return _page(
            "Оригиналы",
            '<a href="/coverage">← Контроль полноты</a><h1>Оригиналы</h1><p>'
            + html.escape(NOT_BUILT)
            + "</p>",
        )
    esc = html.escape
    query = params.get("q", [""])[0][:200]
    try:
        number = max(0, min(10000, int(params.get("page", ["0"])[0])))
    except ValueError:
        number = 0
    rows = [
        x for x in inventory["files"] if query.casefold() in x["path"].casefold()
    ]
    entries = rows[number * PAGE_SIZE : (number + 1) * PAGE_SIZE]
    links = "".join(
        f'<li><a href="/original?key={path_key(x["path"])}">'
        f'{esc(x["path"])}</a></li>'
        for x in entries
    )
    more = ""
    if (number + 1) * PAGE_SIZE < len(rows):
        more = (
            '<a href="/sources?'
            + esc(urlencode({"q": query, "page": number + 1}))
            + '">Следующая страница</a>'
        )
    body = (
        '<a href="/coverage">← Контроль полноты</a><h1>Оригиналы</h1>'
        f'<p>Инвентарь от {esc(inventory["checked_at"])}. Найдено: '
        f"{len(rows)}. Это физические файлы, а не число юридических "
        "документов.</p>"
        '<form><label>Поиск по имени/папке <input name="q" value="'
        + esc(query, quote=True)
        + '"></label><button>Найти</button></form>'
        f"<ul>{links}</ul>{more}"
    )
    return _page("Оригиналы", body)
