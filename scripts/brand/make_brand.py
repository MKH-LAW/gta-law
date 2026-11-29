"""Generate GTA Law brand SVGs (logo mark, README banners, social preview).

Usage: python3 scripts/brand/make_brand.py docs/assets
Then copy docs/assets/logo.svg to dashboard/static/logo.svg. Render the PNG
social preview from social-preview.svg (1280x640) with any SVG renderer and
refresh its hash in scripts/privacy/reviewed-binaries.txt.
"""

import sys
from pathlib import Path

OUT = Path(sys.argv[1])
SERIF = "Georgia, 'Times New Roman', 'Liberation Serif', serif"
SANS = (
    "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, "
    "'Noto Sans', sans-serif"
)
GREEN = "#1f4e46"
CREAM = "#f3ead3"
GOLD = "#c9a45c"


def mark(x: float, y: float, s: float) -> str:
    """Logo mark: green rounded square, section sign, chain of three nodes."""
    k = s / 128
    return f"""<g transform="translate({x} {y}) scale({k})">
  <rect width="128" height="128" rx="28" fill="{GREEN}"/>
  <rect x="5" y="5" width="118" height="118" rx="24" fill="none"
        stroke="{GOLD}" stroke-opacity=".55" stroke-width="2"/>
  <text x="64" y="86" text-anchor="middle" font-family="{SERIF}"
        font-size="78" font-weight="700" fill="{CREAM}">§</text>
  <g stroke="{GOLD}" stroke-width="3" stroke-linecap="round">
    <line x1="34" y1="104" x2="58" y2="104"/>
    <line x1="70" y1="104" x2="94" y2="104"/>
  </g>
  <g fill="{GOLD}">
    <circle cx="28" cy="104" r="6"/>
    <circle cx="64" cy="104" r="6"/>
    <circle cx="100" cy="104" r="6"/>
  </g>
</g>"""


def svg(w: int, h: int, body: str, title: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img" aria-label="{title}">\n'
        f"<title>{title}</title>\n{body}\n</svg>\n"
    )


def banner(theme: str, line1: str, line2: str, size1: int = 30) -> str:
    bg, title, sub, faint = {
        "light": ("#f7f5ef", GREEN, "#3f4f4c", "#6f7d7a"),
        "dark": ("#0d1117", "#efe7d2", "#c3ceca", "#8b9894"),
    }[theme]
    body = f"""<rect width="1280" height="320" rx="24" fill="{bg}"/>
{mark(88, 72, 176)}
<text x="310" y="168" font-family="{SERIF}" font-size="92" font-weight="700"
      fill="{title}">GTA Law</text>
<rect x="314" y="190" width="72" height="4" rx="2" fill="{GOLD}"/>
<text x="312" y="238" font-family="{SANS}" font-size="{size1}" fill="{sub}">{line1}</text>
<text x="312" y="278" font-family="{SANS}" font-size="23" fill="{faint}">{line2}</text>"""
    return svg(1280, 320, body, "GTA Law")


EN = (
    "Evidence-first legal paperwork with an AI agent",
    "Courts · ФССП · Prosecutors · Госуслуги — local-first, auditable, open",
)
RU = (
    "Юридические документы с ИИ-агентом: от источника к доказательству",
    "Суды · ФССП · прокуратура · Госуслуги — локально и проверяемо",
)

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "logo.svg").write_text(svg(128, 128, mark(0, 0, 128), "GTA Law"), "utf-8")
for theme in ("light", "dark"):
    (OUT / f"banner-{theme}.svg").write_text(banner(theme, *EN), "utf-8")
    (OUT / f"banner-ru-{theme}.svg").write_text(banner(theme, *RU, size1=25), "utf-8")

social = f"""<rect width="1280" height="640" fill="#f7f5ef"/>
<rect x="0" y="600" width="1280" height="40" fill="{GREEN}"/>
{mark(552, 96, 176)}
<text x="640" y="370" text-anchor="middle" font-family="{SERIF}" font-size="96"
      font-weight="700" fill="{GREEN}">GTA Law</text>
<rect x="604" y="394" width="72" height="4" rx="2" fill="{GOLD}"/>
<text x="640" y="452" text-anchor="middle" font-family="{SANS}" font-size="34"
      fill="#3f4f4c">{EN[0]}</text>
<text x="640" y="500" text-anchor="middle" font-family="{SANS}" font-size="26"
      fill="#6f7d7a">Courts · ФССП · Prosecutors · Госуслуги</text>"""
(OUT / "social-preview.svg").write_text(svg(1280, 640, social, "GTA Law"), "utf-8")
print("ok")
