"""Graph refresh and confirmed writes to the control-action journal.

The vault (Markdown snapshots and registries) is canon. The graph is a
disposable projection of it. The only canonical file the dashboard ever
appends to is the control-action journal, and only through
:func:`confirm`, after an explicit confirmation of a saved proposal.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

try:  # POSIX only; elsewhere the in-process lock is used alone.
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

from dashboard import settings
import build_court_graph_registry as graph  # noqa: E402
import court_control_actions as actions  # noqa: E402
import run_court_dashboard as upstream  # noqa: E402
import vault_config  # noqa: E402

REGISTRY_KEYS = (
    "relation_index",
    "chain_registry",
    "file_lookup_index",
    "file_variant_index",
    "deadlines",
    "control_actions",
    "deadline_policy",
    "authority_aliases",
)
PROPOSAL_MARKER = "dashboard-proposal:"
_THREAD_LOCK = threading.RLock()


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, value: Any) -> None:
    """Write JSON atomically (temporary file, fsync, rename)."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def read_json(path: Path) -> Any:
    """Return parsed JSON, or ``None`` when absent or unreadable."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


@contextmanager
def lock(state: Path) -> Iterator[None]:
    """Serialise rebuilds and confirmed writes (threads and processes)."""
    state.mkdir(parents=True, exist_ok=True, mode=0o700)
    with _THREAD_LOCK, (state / "canonical.lock").open("a") as stream:
        if fcntl is not None:
            fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def registry_files(root: Path) -> list[Path]:
    """Canonical inputs of the graph that exist in this vault."""
    paths = sorted(root.glob(vault_config.SNAPSHOT_GLOB))
    for key in REGISTRY_KEYS:
        path = root / vault_config.layout_path(key)
        if path.is_file():
            paths.append(path)
    return paths


def manifest(root: Path) -> dict[str, str]:
    """SHA-256 of every canonical input, keyed by vault-relative path."""
    result: dict[str, str] = {}
    for path in registry_files(root):
        try:
            key = path.relative_to(root).as_posix()
        except ValueError:
            key = path.as_posix()
        result[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _rebuild(root: Path, db_path: Path) -> dict[str, str]:
    """Rebuild the graph (atomic replace) and check its integrity."""
    counts = graph.build_graph(root, db_path)
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as con:
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Graph integrity check failed")
        if con.execute("PRAGMA foreign_key_check").fetchone():
            raise RuntimeError("Graph foreign key check failed")
    return counts


def refresh(cfg: "settings.Settings", force: bool = False) -> dict[str, Any]:
    """Rebuild the graph when canonical inputs changed; return the status."""
    with lock(cfg.state):
        prior = read_json(cfg.status_path) or {}
        status: dict[str, Any] = {**prior, "last_attempt": now()}
        try:
            before = manifest(cfg.root)
            fingerprint = digest(before)
            if (
                force
                or fingerprint != prior.get("source_digest")
                or not cfg.db_path.is_file()
            ):
                counts = _rebuild(cfg.root, cfg.db_path)
                if manifest(cfg.root) != before:
                    raise RuntimeError(
                        "Canonical inputs changed during the build; retry"
                    )
                status.update(
                    counts=counts,
                    source_digest=fingerprint,
                    source_files=len(before),
                )
            status.update(last_success=now(), error=None)
            write_json(cfg.status_path, status)
            return status
        except Exception as exc:
            status.update(error=type(exc).__name__, last_failure=now())
            write_json(cfg.status_path, status)
            raise


def status(cfg: "settings.Settings") -> dict[str, Any]:
    """Freshness of the graph relative to the canonical inputs."""
    recorded = read_json(cfg.status_path) or {}
    stamp = recorded.get("last_success")
    age = None
    if stamp:
        age = (
            dt.datetime.now(dt.timezone.utc)
            - dt.datetime.fromisoformat(stamp)
        ).total_seconds()
    ready = cfg.db_path.is_file()
    stale = (
        not ready
        or digest(manifest(cfg.root)) != recorded.get("source_digest")
    )
    return {
        **recorded,
        "mode": "local",
        "ready": ready,
        "age_seconds": age,
        "stale": stale,
        "confirmation_available": cfg.confirm_enabled,
        "evidence_search": cfg.evidence_command is not None,
    }


def confirm(
    cfg: "settings.Settings", item: dict[str, Any], expected_digest: str
) -> dict[str, Any]:
    """Append one reviewed proposal to the journal (idempotent, guarded).

    Raises ``ValueError`` when confirmation is disabled, when the vault
    changed since the page was loaded, or when the event is not valid.
    """
    if not cfg.confirm_enabled:
        raise ValueError("Запись в журнал отключена (режим только чтения)")
    with lock(cfg.state):
        journal = cfg.root / graph.CONTROL_ACTIONS
        events = actions.read_events(journal)
        marker = PROPOSAL_MARKER + str(item["id"])
        existing = next(
            (e for e in events if e.get("recorded_by") == marker), None
        )
        if existing:
            return {
                "event_id": existing["event_id"],
                "action_id": existing["action_id"],
                "already_saved": True,
            }
        if expected_digest != digest(manifest(cfg.root)):
            raise ValueError(
                "Реестры изменились. Обновите страницу и проверьте "
                "предложение заново."
            )
        # Validate against a freshly built graph, not a stale projection.
        _rebuild(cfg.root, cfg.db_path)
        backup = cfg.backups / (str(item["id"]) + ".jsonl")
        backup.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if not backup.exists():
            if journal.exists():
                shutil.copy2(journal, backup)
            else:
                backup.write_bytes(b"")
        event = dict(item["event"], recorded_by=marker)
        return upstream.submit_action_event(cfg.root, cfg.db_path, event)
