"""Fixtures: a throw-away copy of the demo vault and a live local server."""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from dashboard import settings, vault_runtime  # noqa: E402

from dashboard_support import DEMO_VAULT, Client, serve  # noqa: E402


@pytest.fixture(autouse=True)
def _clean_gta_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests must not depend on a developer's GTA_* settings."""
    for name in list(os.environ):
        if name.startswith("GTA_"):
            monkeypatch.delenv(name)


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    """Copy of ``examples/demo-vault`` in a temporary directory."""
    target = tmp_path / "vault"
    shutil.copytree(
        DEMO_VAULT, target, ignore=shutil.ignore_patterns("__pycache__")
    )
    return target.resolve()


@pytest.fixture
def cfg(vault: Path) -> settings.Settings:
    config = settings.Settings(root=vault)
    vault_runtime.refresh(config)
    return config


@pytest.fixture
def client(cfg: settings.Settings) -> Iterator[Client]:
    yield from serve(cfg)
