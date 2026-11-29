"""Build every README figure into docs/diagrams/*.svg.

Usage: python3 scripts/diagrams/build.py
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import set_a  # noqa: E402

import set_b  # noqa: E402
import set_c  # noqa: E402

OUT = HERE.parent.parent / "docs" / "diagrams"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    makers = list(set_a.ALL) + list(set_b.ALL) + list(set_c.ALL)
    warnings = 0
    for make in makers:
        d = make()
        (OUT / f"{d.name}.svg").write_text(d.svg() + "\n", encoding="utf-8")
        for w in d.warn:
            warnings += 1
            print(f"WARN {d.name}: {w}")
        print(f"ok   {d.name}.svg")
    print(f"{len(makers)} figures, {warnings} warnings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
