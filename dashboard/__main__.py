"""``python3 -m dashboard`` starts the dashboard."""

from __future__ import annotations

import sys

from dashboard.app import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
