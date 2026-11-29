#!/usr/bin/env python3
"""Report font-colour and basic page-setup problems in a .docx (stdlib only).

Usage: check_docx_format.py FILE.docx

Exit code 0 when no colour problems were found, 1 otherwise. Page setup is
reported for information only (a user template may legitimately differ).
"""
from __future__ import annotations

import re
import sys
import zipfile

PARTS = re.compile(r"^word/(document|styles|header\d*|footer\d*)\.xml$")
COLOR = re.compile(r"<w:color\b[^>]*>")
THEME = re.compile(r'w:theme(Color|Tint|Shade)="')
VAL = re.compile(r'w:val="([^"]*)"')
PGSZ = re.compile(r"<w:pgSz\b[^>]*>")
PGMAR = re.compile(r"<w:pgMar\b[^>]*>")


def twips_to_cm(value: str) -> str:
    return f"{int(value) * 2.54 / 1440:.2f}"


def check(path: str) -> int:
    problems = 0
    with zipfile.ZipFile(path) as zf:
        for name in sorted(zf.namelist()):
            if not PARTS.match(name):
                continue
            xml = zf.read(name).decode("utf-8", "replace")
            for tag in COLOR.findall(xml):
                val = VAL.search(tag)
                color = (val.group(1) if val else "").lower()
                if THEME.search(tag):
                    print(f"{name}: theme colour attribute in {tag}")
                    problems += 1
                elif color not in ("000000", "auto"):
                    print(f"{name}: non-black colour {color!r}")
                    problems += 1
            if name == "word/document.xml":
                for pg in PGSZ.findall(xml)[:1]:
                    w = re.search(r'w:w="(\d+)"', pg)
                    h = re.search(r'w:h="(\d+)"', pg)
                    if w and h:
                        print(
                            "page size cm:",
                            twips_to_cm(w.group(1)),
                            "x",
                            twips_to_cm(h.group(1)),
                        )
                for pm in PGMAR.findall(xml)[:1]:
                    for side in ("left", "right", "top", "bottom"):
                        m = re.search(rf'w:{side}="(\d+)"', pm)
                        if m:
                            print(f"margin {side} cm:", twips_to_cm(m.group(1)))
                if "<w:ins " in xml or "<w:del " in xml:
                    print("document.xml: tracked changes present")
                    problems += 1
        if "word/comments.xml" in zf.namelist():
            print("comments.xml present: remove comments from a filing copy")
            problems += 1
    print("colour/changes problems:", problems)
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(check(sys.argv[1]))
