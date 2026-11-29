"""Locations and options of the dashboard.

Everything is derived from the vault root and the ``GTA_*`` variables of
``tools/CONFIG.md``. The only variable added here is
``GTA_EVIDENCE_SEARCH_COMMAND`` (optional, see ``evidence_search.py``).
The code of the vault tools is imported from ``tools/``; nothing is copied.
"""

from __future__ import annotations

import os
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
TOOLS_DIR = PACKAGE_DIR.parent / "tools"

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import court_dashboard_data as data  # noqa: E402
import vault_config  # noqa: E402

ENV_EVIDENCE_COMMAND = "GTA_EVIDENCE_SEARCH_COMMAND"
STATE_SUBDIR = "dashboard"


def state_dir(root: Path) -> Path:
    """Folder for outbox, backups, audit and status (disposable, not canon)."""
    return vault_config.runtime_dir(root) / STATE_SUBDIR


def evidence_command() -> list[str] | None:
    """Command of the optional evidence-search adapter, or ``None``."""
    raw = os.environ.get(ENV_EVIDENCE_COMMAND, "").strip()
    return shlex.split(raw) if raw else None


@dataclass(frozen=True)
class Settings:
    """Resolved configuration of one dashboard instance."""

    root: Path
    confirm_enabled: bool = True
    evidence_command: tuple[str, ...] | None = None

    @property
    def db_path(self) -> Path:
        return self.root / data.DEFAULT_GRAPH_DB

    @property
    def state(self) -> Path:
        return state_dir(self.root)

    @property
    def outbox(self) -> Path:
        return self.state / "outbox"

    @property
    def backups(self) -> Path:
        return self.state / "journal-backups"

    @property
    def audit_path(self) -> Path:
        return self.state / "completeness-audit.json"

    @property
    def inventory_path(self) -> Path:
        return self.state / "original-source-inventory.json"

    @property
    def status_path(self) -> Path:
        return self.state / "sync-status.json"
