"""Shared fixtures. Every document below is fictional test data."""

from __future__ import annotations

import shutil
import sys
import textwrap
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from extraction.config import Config  # noqa: E402

LONG_TEXT = (
    "Fictional notice of a hearing about a made-up dispute between two"
    " invented parties. The text is long enough to count as a real read."
    " It repeats itself on purpose so that the length check passes. "
) * 2


def _pdf_bytes(pages: list[str]) -> bytes:
    """Smallest valid PDF: one Helvetica text line per page (ASCII only)."""
    objects: list[bytes] = []
    count = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(count))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {count} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, text in enumerate(pages):
        content_id = 5 + 2 * i
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792]"
                f" /Resources << /Font << /F1 3 0 R >> >>"
                f" /Contents {content_id} 0 R >>"
            ).encode()
        )
        if text:
            lines = textwrap.wrap(text, 70)
            shown = " T* ".join(
                "(" + ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") Tj"
                for ln in lines
            )
            stream = f"BT /F1 12 Tf 14 TL 40 740 Td {shown} ET".encode()
        else:
            stream = b""
        objects.append(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
            + stream + b"\nendstream"
        )
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0" * 10 + b" 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


def write_pdf(path: Path, pages: list[str]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(_pdf_bytes(pages))
    return path


def write_docx(path: Path, paragraphs: list[str]) -> Path:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = "".join(
        f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:document xmlns:w="{ns}"><w:body>{body}</w:body></w:document>'
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", xml)
    return path


@pytest.fixture
def cfg(tmp_path: Path) -> Config:
    """A vault + sources tree with MarkItDown disabled and no OCR language."""
    vault = tmp_path / "vault"
    sources = tmp_path / "sources"
    vault.mkdir()
    sources.mkdir()
    return Config(
        vault_root=vault,
        sources_root=sources,
        work_root=vault / ".gta-runtime" / "extraction",
        markitdown_python=None,
    )


def have(tool: str) -> bool:
    return shutil.which(tool) is not None


requires_poppler = pytest.mark.skipif(
    not (have("pdftotext") and have("pdftoppm") and have("pdfinfo")),
    reason="Poppler (pdftotext/pdftoppm/pdfinfo) not installed",
)


def ocr_ready(languages: str = "eng") -> bool:
    """True when Tesseract with the given languages and Poppler are present."""
    import subprocess

    if not (have("tesseract") and have("pdftoppm") and have("pdfinfo")):
        return False
    out = subprocess.run(
        ["tesseract", "--list-langs"], capture_output=True, text=True, check=False
    ).stdout.split()
    return all(lang in out for lang in languages.split("+"))


requires_ocr = pytest.mark.skipif(
    not ocr_ready("eng"), reason="Tesseract (eng) and Poppler not installed"
)


def write_noise_png(path: Path, width: int = 400, height: int = 300) -> Path:
    """A PNG of pseudo-random grey noise: no readable text."""
    import random
    import struct
    import zlib

    rng = random.Random(7)
    raw = b"".join(
        b"\x00" + bytes(rng.randrange(256) for _ in range(width))
        for _ in range(height)
    )

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return (
            struct.pack(">I", len(data)) + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)
    return path
