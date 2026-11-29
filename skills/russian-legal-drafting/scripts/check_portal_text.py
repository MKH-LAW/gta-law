#!/usr/bin/env python3
"""Check a text against a web-form field profile (stdlib only).

Usage:
  check_portal_text.py FILE [--max-chars N] [--allowed-punct ". , : - — /"]
                            [--forbidden "№ « » \\" ( ) ;"] [--keep-newlines]

Counts characters the way most forms do (every character including spaces,
a line break counts as one), lists forbidden or non-whitelisted punctuation
with line numbers, and flags hidden or unusual Unicode. The profile is a
recorded local profile, not a universal rule: always confirm the limit and the
permitted symbols on the live field and pass them in.
Exit code 0 when the text passes, 1 otherwise.
"""
from __future__ import annotations

import argparse
import sys
import unicodedata

DEFAULT_ALLOWED = ". , : - — /"
DEFAULT_FORBIDDEN = '№ « » " ( ) ;'


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file")
    ap.add_argument("--max-chars", type=int, default=10000)
    ap.add_argument("--allowed-punct", default=DEFAULT_ALLOWED)
    ap.add_argument("--forbidden", default=DEFAULT_FORBIDDEN)
    ap.add_argument(
        "--keep-newlines",
        action="store_true",
        help="count CRLF as two characters (default: normalised to one)",
    )
    args = ap.parse_args(argv)

    with open(args.file, encoding="utf-8", newline="") as fh:
        text = fh.read()
    counted = text if args.keep_newlines else text.replace("\r\n", "\n")
    allowed = set(args.allowed_punct.split())
    forbidden = set(args.forbidden.split())

    problems: list[str] = []
    n = len(counted)
    print(f"characters: {n} (limit {args.max_chars})")
    if n > args.max_chars:
        problems.append(f"over the limit by {n - args.max_chars}")

    for lineno, line in enumerate(counted.split("\n"), start=1):
        for ch in line:
            cat = unicodedata.category(ch)
            if ch in forbidden:
                problems.append(f"line {lineno}: forbidden {ch!r}")
            elif cat.startswith("P") or cat.startswith("S"):
                if ch not in allowed:
                    problems.append(
                        f"line {lineno}: not in whitelist {ch!r} "
                        f"(U+{ord(ch):04X})"
                    )
            elif cat in ("Cf", "Cc", "Zl", "Zp") and ch not in "\t":
                problems.append(
                    f"line {lineno}: hidden/control U+{ord(ch):04X}"
                )
            elif cat == "Zs" and ch != " ":
                problems.append(
                    f"line {lineno}: unusual space U+{ord(ch):04X}"
                )
    for p in problems[:50]:
        print(p)
    if len(problems) > 50:
        print(f"... and {len(problems) - 50} more")
    print("RESULT:", "FAIL" if problems else "PASS")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
