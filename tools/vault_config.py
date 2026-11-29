"""Shared configuration for the vault tools.

Every path, host and owner-specific value the tools need is resolved here, so
that no other module hard-codes a location. Values come from environment
variables, with defaults that are relative to the vault root. See
``tools/CONFIG.md`` for the full table.

Only the standard library is used.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ENV_VAULT_ROOT = "GTA_VAULT_ROOT"
ENV_SOURCES_ROOT = "GTA_SOURCES_ROOT"
ENV_SOURCE_INVENTORY = "GTA_SOURCE_INVENTORY"
ENV_DERIVED_DIR = "GTA_DERIVED_DIR"
ENV_RUNTIME_DIR = "GTA_RUNTIME_DIR"
ENV_TIMEZONE = "GTA_TIMEZONE"
ENV_OBSIDIAN_VAULT_NAME = "GTA_OBSIDIAN_VAULT_NAME"
ENV_OPEN_COMMAND = "GTA_OPEN_COMMAND"
ENV_DASHBOARD_HOST = "GTA_DASHBOARD_HOST"
ENV_DASHBOARD_PORT = "GTA_DASHBOARD_PORT"

#: Logical prefix that snapshots use for original files. It stays the same in
#: the Markdown; ``GTA_SOURCES_ROOT`` only changes where the prefix points.
SOURCES_PREFIX = "raw/sources"

#: Canonical registry files, relative to the vault root. Each can be
#: overridden by the environment variable named in the second column.
LAYOUT: dict[str, tuple[str, str]] = {
    "relation_index": (
        "wiki/document-relationship-index.md",
        "GTA_RELATION_INDEX",
    ),
    "chain_registry": (
        "wiki/procedural-chain-registry.md",
        "GTA_CHAIN_REGISTRY",
    ),
    "file_lookup_index": (
        "wiki/file-lookup-index.md",
        "GTA_FILE_LOOKUP_INDEX",
    ),
    "file_variant_index": (
        "wiki/file-variant-index.md",
        "GTA_FILE_VARIANT_INDEX",
    ),
    "deadlines": ("registry/deadlines.jsonl", "GTA_DEADLINES"),
    "control_actions": (
        "registry/control-actions.jsonl",
        "GTA_CONTROL_ACTIONS",
    ),
    "deadline_policy": (
        "registry/deadline-policy.json",
        "GTA_DEADLINE_POLICY",
    ),
    "authority_aliases": (
        "registry/authority-aliases.json",
        "GTA_AUTHORITY_ALIASES",
    ),
}
SNAPSHOT_GLOB = "wiki/document-snapshots/DOC-*.md"


def vault_root(explicit: Path | str | None = None) -> Path:
    """Return the vault root.

    Order: explicit value, ``GTA_VAULT_ROOT``, the nearest ancestor of the
    current directory that holds ``wiki/index.md``, the current directory.
    """
    if explicit:
        return Path(explicit).expanduser().resolve()
    configured = os.environ.get(ENV_VAULT_ROOT, "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    here = Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / "wiki" / "index.md").is_file():
            return candidate
    return here


def layout_path(key: str) -> Path:
    """Return a registry path (relative to the vault unless absolute)."""
    default, env_name = LAYOUT[key]
    configured = os.environ.get(env_name, "").strip()
    return Path(configured or default)


def derived_dir() -> Path:
    """Disposable derived data (relative to the vault root unless absolute)."""
    return Path(os.environ.get(ENV_DERIVED_DIR, "").strip() or "derived")


def sources_root(root: Path) -> Path:
    """Directory that ``raw/sources/...`` paths in snapshots resolve to."""
    configured = os.environ.get(ENV_SOURCES_ROOT, "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return root / SOURCES_PREFIX


def runtime_dir(root: Path) -> Path:
    """Generated inventory, locks and caches. Not legal canon."""
    configured = os.environ.get(ENV_RUNTIME_DIR, "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return root / ".gta-runtime"


def source_inventory_path(root: Path) -> Path:
    """Optional JSON inventory of originals that are not on this machine."""
    configured = os.environ.get(ENV_SOURCE_INVENTORY, "").strip()
    if configured:
        return Path(configured).expanduser()
    return runtime_dir(root) / "source-inventory.json"


def resolve_source_path(root: Path, source_path: str) -> Path | None:
    """Map a vault-relative source path to a filesystem path.

    Absolute paths and ``..`` are rejected. A path under ``raw/sources/`` is
    mapped to ``GTA_SOURCES_ROOT`` when that variable is set and
    ``raw/sources`` is not a symlink; every other path stays inside the vault.
    """
    candidate = Path(source_path)
    if candidate.is_absolute() or ".." in candidate.parts:
        return None
    prefix = Path(SOURCES_PREFIX).parts
    parts = candidate.parts
    if (
        parts[: len(prefix)] == prefix
        and os.environ.get(ENV_SOURCES_ROOT, "").strip()
        and not (root / SOURCES_PREFIX).is_symlink()
    ):
        return sources_root(root).joinpath(*parts[len(prefix):])
    return root / candidate


def source_search_dirs(root: Path) -> list[tuple[str, Path]]:
    """Return ``(vault-relative prefix, directory)`` pairs to index."""
    found = [("raw", root / "raw"), ("uploads", root / "uploads")]
    if sources_root(root) != root / SOURCES_PREFIX:
        found.append((SOURCES_PREFIX, sources_root(root)))
    return found


def timezone() -> ZoneInfo:
    """Time zone used for "today" in deadline control (default Moscow)."""
    return ZoneInfo(os.environ.get(ENV_TIMEZONE, "").strip() or "Europe/Moscow")


def obsidian_vault_name(root: Path) -> str:
    """Vault name registered in Obsidian; defaults to the folder name."""
    return os.environ.get(ENV_OBSIDIAN_VAULT_NAME, "").strip() or root.name


def open_with_system(target: str) -> None:
    """Open a file or URI with the platform's default handler."""
    override = os.environ.get(ENV_OPEN_COMMAND, "").strip()
    if override:
        command = [*override.split(), target]
    elif sys.platform == "darwin":
        command = ["open", target]
    elif sys.platform.startswith("win"):
        os.startfile(target)  # type: ignore[attr-defined]
        return
    else:
        command = ["xdg-open", target]
    subprocess.run(command, check=False)


def dashboard_host() -> str:
    """Interface the dashboard binds to; loopback unless overridden."""
    return os.environ.get(ENV_DASHBOARD_HOST, "").strip() or "127.0.0.1"


def dashboard_port() -> int:
    """Preferred dashboard port."""
    raw = os.environ.get(ENV_DASHBOARD_PORT, "").strip()
    return int(raw) if raw else 8765


def read_json_file(path: Path) -> Any:
    """Read a JSON file; return ``None`` when it does not exist."""
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


