#!/usr/bin/env python3
"""Heuristic privacy/secret scan of a Git work tree and its full history.

Not a guarantee: it finds common leak shapes (home-directory paths, e-mail
addresses, private IPs, key/token shapes, phone/INN/SNILS-like numbers) plus
any terms from an optional external deny-list. Keep the deny-list OUTSIDE the
repository: it names the things you must not leak.

Text files are scanned by content. Anything that is not text (PDF, Word,
images) is a finding unless it is listed, with its SHA-256, in the reviewed
binaries file (default ``scripts/privacy/reviewed-binaries.txt``: one
``<sha256>  <path>`` per line). A changed file no longer matches its hash and
is reported again, so it has to be reviewed again.

Usage: python3 scripts/privacy/scan_repo.py [--root DIR] [--denylist FILE]
           [--reviewed-binaries FILE] [--no-history]
Exit status 1 when anything is found, 0 otherwise.
A line containing the marker ``scan-ignore`` is skipped (use sparingly, after review).
"""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

# Patterns are assembled from pieces so this file does not match itself.
_U, _H, _V = "/Us" + "ers/", "/ho" + "me/", "/Vol" + "umes/"
PATTERNS: dict[str, re.Pattern[str]] = {
    "home-dir path": re.compile(rf"({re.escape(_U)}|{re.escape(_H)})[\w.-]+"),
    "volume path": re.compile(re.escape(_V)),
    "windows user path": re.compile(r"[A-Za-z]:\\\\?(?:Users|Documents and Settings)\\\\?[\w.-]+"),
    "e-mail": re.compile(r"\b(?!noreply@)[\w.+-]+@(?!example\.(?:com|org|net|invalid)\b)[\w-]+(?:\.[\w-]+)+"),
    "IPv4": re.compile(r"\b(?!127\.0\.0\.1\b|0\.0\.0\.0\b|192\.0\.2\.|198\.51\.100\.|203\.0\.113\.)"
                       r"(?:\d{1,3}\.){3}\d{1,3}\b(?<!\.0)"),
    "private key block": re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
    "AWS key id": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "API-key shape": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}\b"),
    "credential assignment": re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|passw(?:or)?d)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"),
    "phone-like": re.compile(r"(?<!\d)(?:\+7|8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)"),
    "SNILS-like": re.compile(r"\b\d{3}-\d{3}-\d{3}[ -]\d{2}\b"),
    "INN-like (10/12 digits)": re.compile(r"(?<![\w.-])(?:\d{10}|\d{12})(?![\w.-])"),
    "passport-like": re.compile(r"\b\d{2} \d{2} \d{6}\b"),
}
TEXT_SUFFIXES = {".py", ".md", ".txt", ".toml", ".cfg", ".ini", ".yml", ".yaml", ".json", ".sh",
                 ".jsonl", ".csv", ".html", ".css", ".js", ".svg", ".example", ".gitignore", ""}
DEFAULT_REVIEWED_BINARIES = Path("scripts/privacy/reviewed-binaries.txt")


def is_text_name(path: Path) -> bool:
    """True when the file is scanned as text by its name (suffix or dotenv name)."""
    return path.suffix.lower() in TEXT_SUFFIXES or path.name.startswith(".env")


def load_reviewed_binaries(path: Path) -> dict[str, str]:
    """Read ``<sha256>  <path>`` lines into {path: sha256}; blank lines and # comments are skipped."""
    reviewed: dict[str, str] = {}
    if not path.is_file():
        return reviewed
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        digest, _, name = line.partition(" ")
        reviewed[name.strip()] = digest.strip().lower()
    return reviewed


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          check=False)
    return proc.stdout


def scan_text(label: str, text: str, denylist: list[str]) -> list[str]:
    """Findings for one blob of text."""
    found = []
    lowered = text.lower()
    for number, line in enumerate(text.splitlines(), start=1):
        if "scan-ignore" in line:  # reviewed false positive or deliberate scanner test data
            continue
        for name, pattern in PATTERNS.items():
            if pattern.search(line):
                found.append(f"{label}:{number}: {name}: {line.strip()[:100]}")
    for term in denylist:
        if term.lower() in lowered:
            found.append(f"{label}: deny-listed term present ({term[:3]}…)")
    return found


def _scan_binary(rel: str, path: Path, reviewed: dict[str, str], denylist: list[str]) -> list[str]:
    """A non-text file passes only when its hash matches the reviewed list."""
    data = path.read_bytes()
    found = []
    expected = reviewed.get(rel)
    if expected is None:
        found.append(f"{rel}: non-text file in tree and not in the reviewed-binaries list "
                     "(check content and metadata by hand, then list its sha256)")
    elif expected != hashlib.sha256(data).hexdigest():
        found.append(f"{rel}: non-text file changed since it was reviewed (sha256 differs)")
    for term in denylist:
        if term.lower().encode("utf-8") in data.lower():
            found.append(f"{rel}: deny-listed term present in raw bytes ({term[:3]}…)")
    return found


def scan_worktree(root: Path, denylist: list[str],
                  reviewed: dict[str, str] | None = None) -> list[str]:
    reviewed = reviewed or {}
    files = _git(root, "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    findings: list[str] = []
    present = set()
    for rel in files:
        path = root / rel
        if not path.is_file():
            continue
        present.add(rel)
        if not is_text_name(path):
            findings += _scan_binary(rel, path, reviewed, denylist)
            findings += scan_text(f"{rel} (file name)", rel, denylist)
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            findings.append(f"{rel}: not valid UTF-8 text")
            continue
        findings += scan_text(rel, text, denylist)
        findings += scan_text(f"{rel} (file name)", rel, denylist)
    for rel in sorted(set(reviewed) - present):
        findings.append(f"{rel}: listed as a reviewed binary but not in the tree (remove the entry)")
    return findings


def scan_history(root: Path, denylist: list[str]) -> list[str]:
    if not (root / ".git").exists():
        return ["no .git directory: history not scanned"]
    findings: list[str] = []
    meta = _git(root, "log", "--all", "--format=%H|%an|%ae|%cn|%ce|%s%n%b")
    findings += scan_text("history metadata", meta, denylist)
    names = _git(root, "log", "--all", "--name-only", "--format=")
    findings += scan_text("history file names", names, denylist)
    patch = _git(root, "log", "--all", "-p", "--no-color", "--format=commit %H")
    commit = "?"
    for line in patch.splitlines():
        if line.startswith("commit "):
            commit = line.split()[1][:10]
        elif line.startswith("+") and not line.startswith("+++"):
            findings += scan_text(f"history {commit}", line[1:], denylist)
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", default=".")
    parser.add_argument("--denylist", help="file with one forbidden term per line (keep outside the repo)")
    parser.add_argument("--reviewed-binaries", help="reviewed binaries list "
                        f"(default: <root>/{DEFAULT_REVIEWED_BINARIES})")
    parser.add_argument("--no-history", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    denylist: list[str] = []
    if args.denylist:
        denylist = [ln.strip() for ln in Path(args.denylist).read_text(encoding="utf-8").splitlines()
                    if ln.strip() and not ln.startswith("#")]
    listing = Path(args.reviewed_binaries) if args.reviewed_binaries else root / DEFAULT_REVIEWED_BINARIES
    findings = scan_worktree(root, denylist, load_reviewed_binaries(listing))
    if not args.no_history:
        findings += scan_history(root, denylist)
    for item in findings:
        print(item)
    print(f"\n{len(findings)} finding(s). This scan is heuristic and does not prove absence of leaks.")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
