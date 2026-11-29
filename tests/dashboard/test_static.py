"""Static files carry no private data and are valid JavaScript."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from dashboard import settings

# Generic guards; the repository scanner (scripts/privacy) holds the names.
PRIVATE = re.compile(
    r"/(?:hom|User|Volum)e?s?/|\bssh\b|№\s*\d|"
    r"\b(?!127\.0\.0\.1\b)\d{1,3}(?:\.\d{1,3}){3}\b",
    re.IGNORECASE,
)
FILES = sorted(settings.STATIC_DIR.iterdir())


def test_static_files_exist() -> None:
    assert {p.name for p in FILES} == {
        "deadline_model.js",
        "logo.svg",
        "panels.css",
        "panels.html",
        "panels.js",
        "workspace.css",
        "workspace.js",
    }


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_no_owner_specific_strings(path) -> None:
    hits = PRIVATE.findall(path.read_text("utf-8"))
    assert hits == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
@pytest.mark.parametrize(
    "path", [p for p in FILES if p.suffix == ".js"], ids=lambda p: p.name
)
def test_javascript_parses(path) -> None:
    subprocess.run(["node", "--check", str(path)], check=True)


def test_python_sources_carry_no_owner_paths() -> None:
    for path in settings.PACKAGE_DIR.glob("*.py"):
        text = path.read_text("utf-8")
        assert not PRIVATE.search(text), path
