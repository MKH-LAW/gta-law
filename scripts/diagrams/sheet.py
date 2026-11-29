"""Write a contact sheet (docs/diagrams/_sheet.html) for visual review."""
import time
from pathlib import Path

d = Path(__file__).resolve().parent.parent.parent / "docs" / "diagrams"
rows = "".join(
    f'<h4 style="font:600 13px sans-serif;margin:18px 0 4px">{p.name}</h4>'
    f'<img src="{p.name}?v={int(time.time())}" style="max-width:1000px;width:100%">'
    for p in sorted(d.glob("*.svg")))
(d / "_sheet.html").write_text(
    f'<body style="margin:20px;background:#fff">{rows}</body>')
