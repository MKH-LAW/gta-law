"""Local dashboard server.

It extends the handler of ``tools/run_court_dashboard.py`` (queues, deadlines,
chains, documents) with: Host/Origin/CSRF checks, a proposal outbox with a
separate confirmation step, a completeness audit, a catalogue of originals
and an optional evidence search. It binds to loopback, has no login, and
never files or sends anything.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import mimetypes
import re
import secrets
import sys
import threading
import time
import uuid
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

from dashboard import completeness, evidence_search, settings, vault_runtime
import court_control_actions as actions  # noqa: E402
import court_dashboard_data as data  # noqa: E402
import run_court_dashboard as upstream  # noqa: E402
import vault_config  # noqa: E402

LOOPBACK = {"127.0.0.1", "localhost"}
ALLOWED_FIELDS = {
    "action_id",
    "event_type",
    "supporting_document_id",
    "candidate_document_id",
    "comment",
    "state",
    "title",
    "due_date",
    "due_date_source",
}
STATIC_FILES = {
    "/panels.js": "text/javascript",
    "/panels.css": "text/css",
    "/workspace.js": "text/javascript",
    "/workspace.css": "text/css",
    "/deadline_model.js": "text/javascript",
    "/logo.svg": "image/svg+xml",
}
MAX_SOURCE_BYTES = 100 * 1024 * 1024
UUID_PATTERN = re.compile(r"[a-f0-9-]{36}")
STARTUP_SNIPPET = """    load().catch(() => {
      document.querySelector('section').innerHTML = '<div class="view active"><div class="panel"><div class="details">Не удалось загрузить данные контроля <button class="icon" onclick="location.reload()" title="Обновить данные">↻</button></div></div></div>';
    });"""
EVIDENCE_BLOCK = re.compile(r"<!--evidence-->.*?<!--/evidence-->", re.S)
OUTBOX_LOCK = threading.Lock()
SEARCH_LOCK = threading.Lock()


def make_html(cfg: settings.Settings, csrf: str) -> str:
    """The page of ``tools/run_court_dashboard.py`` plus the workspace layer.

    The replacements are asserted: if the page of the tools changes, the
    dashboard fails loudly (and its test fails) instead of silently losing
    its layer.
    """
    page = upstream.HTML
    for marker in ("<title>Судебный контроль</title>", "</head>", "<main>",
                   "</body>", STARTUP_SNIPPET,
                   "открыть карточку документа в Obsidian"):
        if marker not in page:
            raise RuntimeError(
                "tools/run_court_dashboard.py changed: " + marker[:40]
            )
    panels = (settings.STATIC_DIR / "panels.html").read_text("utf-8")
    if cfg.evidence_command is None:
        panels = EVIDENCE_BLOCK.sub("", panels)
    page = page.replace(
        "<title>Судебный контроль</title>",
        "<title>Судебный контроль · локальный дашборд</title>",
    )
    page = page.replace(
        "</head>",
        '<link rel="icon" type="image/svg+xml" href="/logo.svg">'
        '<link rel="stylesheet" href="/panels.css">'
        '<link rel="stylesheet" href="/workspace.css">'
        f'<meta name="csrf-token" content="{csrf}">'
        '<meta name="gta-evidence" content="'
        + ("1" if cfg.evidence_command else "0")
        + '"></head>',
    )
    page = page.replace("<main>", panels + "\n<main>")
    page = page.replace(
        "</body>",
        '<script src="/panels.js"></script>'
        '<script src="/deadline_model.js"></script>'
        '<script src="/workspace.js"></script></body>',
    )
    page = page.replace(
        STARTUP_SNIPPET,
        "    // The workspace layer starts loading after layout initialisation.",
    )
    return page.replace(
        "открыть карточку документа в Obsidian",
        "открыть копию карточки в браузере",
    )


def safe_note(root: Path, relative: str) -> Path:
    """Resolve a snapshot path; it must stay inside the snapshot folder."""
    path = (root / relative).resolve()
    base = (root / "wiki/document-snapshots").resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise ValueError("Invalid snapshot path")
    return path


def make_handler(
    cfg: settings.Settings, csrf: str, hosts: set[str]
) -> type[upstream.Handler]:
    """Handler class bound to one configuration (one per server)."""

    class Handler(upstream.Handler):
        root = cfg.root
        db_path = cfg.db_path

        def allowed_host(self) -> bool:
            return self.headers.get("Host") in hosts

        def end_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                "object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            )
            super().end_headers()

        def log_message(self, fmt: str, *args: object) -> None:
            # Never write queries or document identifiers into logs.
            method = getattr(self, "command", "-")
            print(f"http {method} {urlparse(self.path).path}", file=sys.stderr)

        # ------------------------------------------------------------ GET
        def send_file(self, path: Path, inline: set[str]) -> None:
            if path.stat().st_size > MAX_SOURCE_BYTES:
                self.send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
                return
            blob = path.read_bytes()
            suffix = path.suffix.lower()
            mime = mimetypes.guess_type(path.name)[0]
            if suffix in {".txt", ".md"}:
                mime = "text/plain; charset=utf-8"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(blob)))
            self.send_header("Cache-Control", "no-store")
            kind = "inline" if suffix in inline else "attachment"
            self.send_header(
                "Content-Disposition",
                f"{kind}; filename*=UTF-8''{quote(path.name)}",
            )
            self.send_header(
                "X-Source-SHA256", hashlib.sha256(blob).hexdigest()
            )
            self.end_headers()
            self.wfile.write(blob)

        def note_page(self, row: Any) -> bytes:
            note = safe_note(self.root, row["snapshot_path"])
            stamp = vault_runtime.status(cfg).get("last_success") or ""
            uri = data.obsidian_uri(
                vault_config.obsidian_vault_name(self.root),
                row["snapshot_path"],
            )
            doc = quote(row["document_id"])
            return (
                '<!doctype html><html lang="ru"><meta charset="utf-8">'
                "<title>Карточка документа</title>"
                '<link rel="stylesheet" href="/panels.css">'
                '<body class="source-page"><a href="/">← Судебный контроль</a>'
                f"<h1>{html.escape(row['title'])}</h1>"
                "<p>Карточка документа. Граф проверен: "
                f"{html.escape(stamp)}</p>"
                f'<a href="{html.escape(uri)}">Открыть в Obsidian</a> · '
                f'<a href="/source?doc={doc}">Открыть исходный документ</a>'
                f"<pre>{html.escape(note.read_text('utf-8'))}</pre>"
                "</body></html>"
            ).encode("utf-8")

        def do_GET(self) -> None:
            if not self.allowed_host():
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            path = parsed.path
            try:
                self.route_get(path, params)
            except (OSError, ValueError) as exc:
                print("request_error=" + type(exc).__name__, file=sys.stderr)
                self.send_bytes(
                    "Файл сейчас недоступен. Карточки и очереди продолжают "
                    "работать.".encode("utf-8"),
                    "text/plain; charset=utf-8",
                    HTTPStatus.SERVICE_UNAVAILABLE,
                )
            except Exception as exc:
                print("request_error=" + type(exc).__name__, file=sys.stderr)
                self.send_json(
                    {"ok": False, "reason": "Не удалось прочитать данные"},
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                )

        def route_get(self, path: str, params: dict[str, list[str]]) -> None:
            html_type = "text/html; charset=utf-8"
            if path == "/":
                self.send_bytes(make_html(cfg, csrf).encode(), html_type)
            elif path in STATIC_FILES:
                body = (settings.STATIC_DIR / path[1:]).read_bytes()
                self.send_bytes(body, STATIC_FILES[path] + "; charset=utf-8")
            elif path == "/coverage":
                self.send_bytes(completeness.coverage_page(cfg), html_type)
            elif path == "/sources":
                self.send_bytes(completeness.sources_page(cfg, params), html_type)
            elif path == "/original":
                item = completeness.source_by_key(
                    cfg, params.get("key", [""])[0]
                )
                found = (
                    upstream.allowlisted_workspace_file(self.root, item["path"])
                    if item
                    else None
                )
                if found is None:
                    self.send_error(HTTPStatus.NOT_FOUND)
                else:
                    self.send_file(found, {".pdf"})
            elif path in {"/api/status", "/healthz"}:
                state = vault_runtime.status(cfg)
                self.send_json(
                    state,
                    HTTPStatus.OK
                    if state["ready"]
                    else HTTPStatus.SERVICE_UNAVAILABLE,
                )
            elif path == "/api/outbox":
                self.send_json(self.outbox_payload())
            elif path == "/api/coverage":
                audit = completeness.read_audit(cfg)
                if audit is None:
                    self.send_json(
                        {"ok": False, "reason": completeness.NOT_BUILT},
                        HTTPStatus.NOT_FOUND,
                    )
                    return
                self.send_json(
                    {
                        "summary": audit["summary"],
                        "unregistered": completeness.with_keys(
                            audit["unregistered"]
                        ),
                        "registered_missing": completeness.with_keys(
                            audit["registered_missing"]
                        ),
                        "sha_mismatch": completeness.with_keys(
                            audit["sha_mismatch"]
                        ),
                    }
                )
            elif path == "/api/sources":
                inventory = completeness.read_inventory(cfg)
                if inventory is None:
                    self.send_json(
                        {"ok": False, "reason": completeness.NOT_BUILT},
                        HTTPStatus.NOT_FOUND,
                    )
                    return
                inventory["files"] = completeness.with_keys(inventory["files"])
                self.send_json(inventory)
            elif path in {"/note", "/source", "/open"}:
                self.document_route(path, params.get("doc", [""])[0])
            elif path in {"/api/open-note", "/api/open-source",
                          "/api/open-pdf"}:
                self.send_json(
                    {"ok": False, "reason": "Используйте просмотр в браузере"},
                    HTTPStatus.BAD_REQUEST,
                )
            elif path in {"/api/dashboard.json", "/favicon.ico"}:
                super().do_GET()
            else:
                self.send_error(HTTPStatus.NOT_FOUND)

        def document_route(self, path: str, doc_id: str) -> None:
            with data.connect(self.db_path) as con:
                row = con.execute(
                    "SELECT * FROM documents WHERE document_id = ?", (doc_id,)
                ).fetchone()
                if row is None:
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                if path in {"/note", "/open"}:
                    self.send_bytes(
                        self.note_page(row), "text/html; charset=utf-8"
                    )
                    return
                source = upstream.resolve_source_file(self.root, con, doc_id)
            if source is None:
                self.send_bytes(
                    "Исходный файл не найден для этого документа.".encode(),
                    "text/plain; charset=utf-8",
                    HTTPStatus.NOT_FOUND,
                )
                return
            self.send_file(source, {".pdf", ".txt", ".md"})

        def outbox_payload(self) -> dict[str, Any]:
            items = []
            for entry in cfg.outbox.glob("*.json"):
                item = vault_runtime.read_json(entry)
                if isinstance(item, dict):
                    items.append(item)
            items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return {
                "items": items,
                "confirmation_available": cfg.confirm_enabled,
                "current_digest": vault_runtime.digest(
                    vault_runtime.manifest(cfg.root)
                )
                if cfg.confirm_enabled
                else None,
            }

        # ----------------------------------------------------------- POST
        def do_POST(self) -> None:
            if (
                not self.allowed_host()
                or self.headers.get("X-CSRF-Token") != csrf
            ):
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            origin = self.headers.get("Origin")
            if origin and origin not in {"http://" + h for h in hosts}:
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if (
                    not 0 < length <= 32768
                    or self.headers.get_content_type() != "application/json"
                ):
                    raise ValueError("Ожидается небольшой JSON-запрос")
                raw = json.loads(self.rfile.read(length))
                if not isinstance(raw, dict):
                    raise ValueError("Ожидается JSON-объект")
                self.route_post(urlparse(self.path).path, raw)
            except (ValueError, LookupError) as exc:
                self.send_json(
                    {"ok": False, "reason": str(exc)}, HTTPStatus.BAD_REQUEST
                )
            except evidence_search.SearchUnavailable:
                self.send_json(
                    {"ok": False, "reason": "Поиск доказательств сейчас "
                     "недоступен. Основные очереди продолжают работать."},
                    HTTPStatus.SERVICE_UNAVAILABLE,
                )
            except OSError:
                self.send_json(
                    {"ok": False, "reason": "Локальная очередь предложений "
                     "сейчас недоступна."},
                    HTTPStatus.SERVICE_UNAVAILABLE,
                )
            except RuntimeError:
                self.send_json(
                    {"ok": False, "reason": "Данные изменились или "
                     "обновление не завершено. Обновите страницу и "
                     "повторите проверку."},
                    HTTPStatus.CONFLICT,
                )
            except Exception as exc:
                print("request_error=" + type(exc).__name__, file=sys.stderr)
                self.send_json(
                    {"ok": False, "reason": "Не удалось выполнить действие"},
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                )

        def route_post(self, path: str, raw: dict[str, Any]) -> None:
            if path == "/api/refresh":
                self.send_json({"ok": True, **vault_runtime.refresh(cfg)})
            elif path == "/api/search":
                self.search(raw)
            elif path == "/api/actions":
                self.propose(raw)
            elif path == "/api/outbox/cancel":
                self.cancel(raw)
            elif path == "/api/outbox/confirm":
                self.confirm(raw)
            else:
                self.send_error(HTTPStatus.NOT_FOUND)

        def search(self, raw: dict[str, Any]) -> None:
            if cfg.evidence_command is None:
                self.send_json(
                    {"ok": False, "reason": "Поиск доказательств не настроен"},
                    HTTPStatus.NOT_FOUND,
                )
                return
            query = str(raw.get("query", "")).strip()
            if not 2 <= len(query) <= 500:
                raise ValueError("Введите запрос от 2 до 500 символов")
            if not SEARCH_LOCK.acquire(blocking=False):
                self.send_json(
                    {"ok": False, "reason": "Другой поиск ещё выполняется"},
                    HTTPStatus.CONFLICT,
                )
                return
            try:
                self.send_json(evidence_search.search(cfg.evidence_command, query))
            finally:
                SEARCH_LOCK.release()

        def propose(self, raw: dict[str, Any]) -> None:
            if set(raw) - ALLOWED_FIELDS or any(
                not isinstance(v, str) for v in raw.values()
            ):
                raise ValueError("Некорректные поля решения")
            with data.connect(self.db_path) as con:
                actions.prepare_dashboard_event(
                    raw, con, now=dt.datetime.now(dt.timezone.utc)
                )
                row = con.execute(
                    "SELECT title FROM control_actions WHERE action_id = ?",
                    (raw["action_id"],),
                ).fetchone()
            with OUTBOX_LOCK:
                cfg.outbox.mkdir(parents=True, exist_ok=True, mode=0o700)
                entry_id = str(uuid.uuid4())
                item = {
                    "id": entry_id,
                    "created_at": vault_runtime.now(),
                    "status": "awaiting_review",
                    "title": row["title"],
                    "source_digest": vault_runtime.status(cfg).get(
                        "source_digest"
                    ),
                    "event": raw,
                }
                vault_runtime.write_json(cfg.outbox / (entry_id + ".json"), item)
            self.send_json(
                {"ok": True, "draft_id": entry_id, "canonical_saved": False}
            )

        def load_entry(self, raw: dict[str, Any]) -> tuple[Path, dict[str, Any]]:
            entry_id = str(raw.get("id", ""))
            if not UUID_PATTERN.fullmatch(entry_id):
                raise ValueError("Неизвестное предложение")
            entry = cfg.outbox / (entry_id + ".json")
            item = vault_runtime.read_json(entry)
            if not isinstance(item, dict):
                raise ValueError("Неизвестное предложение")
            return entry, item

        def cancel(self, raw: dict[str, Any]) -> None:
            with OUTBOX_LOCK:
                entry, item = self.load_entry(raw)
                if item.get("status") == "saved":
                    raise ValueError("Предложение уже записано в журнал")
                item.update(status="cancelled", cancelled_at=vault_runtime.now())
                vault_runtime.write_json(entry, item)
            self.send_json({"ok": True})

        def confirm(self, raw: dict[str, Any]) -> None:
            if raw.get("confirmed") is not True:
                raise ValueError(
                    "Требуется подтверждение записи в журнал контроля"
                )
            with OUTBOX_LOCK:
                entry, item = self.load_entry(raw)
                if item.get("status") == "cancelled":
                    raise ValueError("Предложение отменено")
                result = vault_runtime.confirm(
                    cfg, item, str(raw.get("current_digest", ""))
                )
                item.update(
                    status="saved",
                    saved_at=vault_runtime.now(),
                    canonical_result=result,
                )
                vault_runtime.write_json(entry, item)
            vault_runtime.refresh(cfg)
            self.send_json({"ok": True, "canonical_saved": True, **result})

    return Handler


def make_server(
    cfg: settings.Settings, host: str, port: int, csrf: str | None = None
) -> ThreadingHTTPServer:
    """Bind a server (``port`` 0 picks a free one) without serving yet."""
    hosts: set[str] = set()
    handler = make_handler(cfg, csrf or secrets.token_urlsafe(32), hosts)
    server = ThreadingHTTPServer((host, port), handler)
    bound = server.server_port
    hosts.update(f"{name}:{bound}" for name in LOOPBACK | {host})
    return server


def refresh_loop(cfg: settings.Settings, interval: float) -> None:
    """Rebuild the graph when canonical inputs change (daemon thread)."""
    while True:
        time.sleep(interval)
        try:
            vault_runtime.refresh(cfg)
        except Exception as exc:
            print("refresh_error=" + type(exc).__name__, file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m dashboard",
        description="Serve the local dashboard of a vault. It never files "
        "or sends anything; decisions are written to the control-action "
        "journal only after an explicit confirmation.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Vault root. Defaults to $GTA_VAULT_ROOT, then the current "
        "directory.",
    )
    parser.add_argument("--host", default=vault_config.dashboard_host())
    parser.add_argument("--port", type=int, default=vault_config.dashboard_port())
    parser.add_argument(
        "--allow-non-loopback",
        action="store_true",
        help="Allow a host other than 127.0.0.1. The dashboard has no "
        "authentication: only use this behind your own access control.",
    )
    parser.add_argument(
        "--no-confirm",
        action="store_true",
        help="Read-only mode: proposals can be saved but never confirmed "
        "into the journal.",
    )
    parser.add_argument(
        "--refresh-interval",
        type=float,
        default=0,
        metavar="SECONDS",
        help="Rebuild the graph in the background when the vault changes "
        "(0 = only at start and on the refresh button).",
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help="Build the completeness audit and the catalogue of originals, "
        "print the summary and exit.",
    )
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    if args.host not in LOOPBACK and not args.allow_non_loopback:
        print(
            "Refusing to bind to a non-loopback host: the dashboard has no "
            "login. Use --allow-non-loopback only behind your own access "
            "control.",
            file=sys.stderr,
        )
        return 2
    root = vault_config.vault_root(args.root)
    cfg = settings.Settings(
        root=root,
        confirm_enabled=not args.no_confirm,
        evidence_command=tuple(settings.evidence_command() or ()) or None,
    )
    try:
        vault_runtime.refresh(cfg)
    except Exception as exc:
        if not cfg.db_path.is_file():
            print(f"Cannot build the graph: {type(exc).__name__}", file=sys.stderr)
            return 1
        print("refresh_error=" + type(exc).__name__, file=sys.stderr)
    if args.audit:
        summary = completeness.build_audit(cfg)["summary"]
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    port = upstream.available_port(args.host, args.port)
    server = make_server(cfg, args.host, port)
    if args.refresh_interval > 0:
        threading.Thread(
            target=refresh_loop,
            args=(cfg, args.refresh_interval),
            daemon=True,
        ).start()
    print(f"http://{args.host}:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        return 0
    return 0
