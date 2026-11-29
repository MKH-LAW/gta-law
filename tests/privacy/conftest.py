"""Make ``scripts/privacy/scan_repo.py`` importable for the scanner tests."""

from __future__ import annotations

import sys
from pathlib import Path

SCAN_DIR = Path(__file__).resolve().parents[2] / "scripts" / "privacy"
if str(SCAN_DIR) not in sys.path:
    sys.path.insert(0, str(SCAN_DIR))
