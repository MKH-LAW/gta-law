"""Tests for the privacy scanner (scripts/privacy/scan_repo.py)."""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest
import scan_repo

# Leak-shaped strings are built from pieces so this file does not trip the scan.
EMAIL = "someone" + "@" + "corp.test"
HOME_PATH = "/Us" + "ers/" + "somebody/notes"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "dev@example.com")
    _git(root, "config", "user.name", "Dev")
    return root


def _write(root: Path, rel: str, content: str | bytes) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        path.write_bytes(content)
    return path


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("name", [
    "app.js", "style.css", "page.html", "logo.svg", "ci.yml", "ci.yaml", "pyproject.toml", "run.sh",
    ".env", ".env.local", ".env.example", "settings.example", "notes.txt", "Dockerfile",
])
def test_text_like_files_are_scanned_for_content(repo: Path, name: str) -> None:
    _write(repo, name, f"contact {EMAIL}\n")
    findings = scan_repo.scan_worktree(repo, [])
    assert any(f.startswith(f"{name}:1: e-mail") for f in findings), findings


def test_clean_text_files_pass(repo: Path) -> None:
    _write(repo, ".env.example", "GTA_VAULT_ROOT=/path/to/vault\n")
    _write(repo, "a.js", "const x = 1;\n")
    assert scan_repo.scan_worktree(repo, []) == []


def test_home_path_in_script_is_found(repo: Path) -> None:
    _write(repo, "run.sh", f"cd {HOME_PATH}\n")
    assert any("home-dir path" in f for f in scan_repo.scan_worktree(repo, []))


def test_unlisted_binary_is_a_finding(repo: Path) -> None:
    _write(repo, "scan.pdf", b"%PDF-1.4 fictional")
    findings = scan_repo.scan_worktree(repo, [], {})
    assert findings == [
        "scan.pdf: non-text file in tree and not in the reviewed-binaries list "
        "(check content and metadata by hand, then list its sha256)"
    ]


def test_reviewed_binary_with_matching_hash_passes(repo: Path) -> None:
    data = b"%PDF-1.4 fictional"
    _write(repo, "docs/scan.pdf", data)
    assert scan_repo.scan_worktree(repo, [], {"docs/scan.pdf": _sha(data)}) == []


def test_changed_reviewed_binary_is_reported_again(repo: Path) -> None:
    _write(repo, "scan.pdf", b"changed after review")
    findings = scan_repo.scan_worktree(repo, [], {"scan.pdf": _sha(b"original")})
    assert findings == ["scan.pdf: non-text file changed since it was reviewed (sha256 differs)"]


def test_stale_allowlist_entry_is_reported(repo: Path) -> None:
    _write(repo, "a.txt", "ok\n")
    findings = scan_repo.scan_worktree(repo, [], {"gone.pdf": _sha(b"x")})
    assert findings == ["gone.pdf: listed as a reviewed binary but not in the tree (remove the entry)"]


def test_denylist_term_inside_reviewed_binary_is_found(repo: Path) -> None:
    data = b"%PDF-1.4 Zebra-Name inside"
    _write(repo, "scan.pdf", data)
    findings = scan_repo.scan_worktree(repo, ["zebra-name"], {"scan.pdf": _sha(data)})
    assert len(findings) == 1 and "raw bytes" in findings[0]


def test_denylist_term_in_file_name_is_found(repo: Path) -> None:
    _write(repo, "zebra-name.md", "fine\n")
    findings = scan_repo.scan_worktree(repo, ["Zebra-Name"])
    assert any("file name" in f for f in findings)


def test_scan_ignore_marker_skips_a_line(repo: Path) -> None:
    _write(repo, "a.md", f"{EMAIL} scan-ignore\n")
    assert scan_repo.scan_worktree(repo, []) == []


def test_load_reviewed_binaries_parses_comments_and_blank_lines(tmp_path: Path) -> None:
    listing = tmp_path / "list.txt"
    listing.write_text(f"# header\n\n{'A' * 64}  dir/a b.pdf  # note\n", encoding="utf-8")
    assert scan_repo.load_reviewed_binaries(listing) == {"dir/a b.pdf": "a" * 64}
    assert scan_repo.load_reviewed_binaries(tmp_path / "missing.txt") == {}


def test_main_uses_default_listing_and_exit_status(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = b"%PDF-1.4 fictional"
    _write(repo, "demo.pdf", data)
    assert scan_repo.main(["--root", str(repo), "--no-history"]) == 1
    listing = _write(repo, "scripts/privacy/reviewed-binaries.txt", f"{_sha(data)}  demo.pdf\n")
    assert listing.is_file()
    assert scan_repo.main(["--root", str(repo), "--no-history"]) == 0
    assert "0 finding(s)" in capsys.readouterr().out


def test_history_scan_finds_removed_secret(repo: Path) -> None:
    _write(repo, "a.md", f"{EMAIL}\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "add")
    _write(repo, "a.md", "clean\n")
    _git(repo, "commit", "-aq", "-m", "remove")
    assert scan_repo.scan_worktree(repo, []) == []
    assert any("e-mail" in f for f in scan_repo.scan_history(repo, []))
