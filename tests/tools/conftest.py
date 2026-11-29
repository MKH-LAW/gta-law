"""Make the ``tools`` modules importable and isolate tests from the environment."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parents[2] / "tools"
TESTS_DIR = Path(__file__).resolve().parent
for directory in (TOOLS_DIR, TESTS_DIR):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))


@pytest.fixture(autouse=True)
def _clean_gta_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests must not depend on a developer's GTA_* settings."""
    import os

    for name in list(os.environ):
        if name.startswith("GTA_"):
            monkeypatch.delenv(name)
