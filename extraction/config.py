"""Configuration read from environment variables (see extraction/CONFIG.md).

No path, host or credential is hard-coded. Paths come from the environment or
from explicit arguments; credentials are never read here.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ENV_VAULT = "GTA_VAULT_ROOT"
ENV_SOURCES = "GTA_SOURCES_ROOT"
ENV_WORK = "GTA_EXTRACTION_WORK"
ENV_PREFIX = "GTA_SOURCES_LOGICAL_PREFIX"
ENV_COLLECTION = "GTA_COLLECTION_TAG"
ENV_TESSDATA = "GTA_TESSDATA_DIR"
ENV_OCR_LANGS = "GTA_OCR_LANGUAGES"
ENV_MARKITDOWN_PYTHON = "GTA_MARKITDOWN_PYTHON"

DEFAULT_PREFIX = "raw/sources"
DEFAULT_COLLECTION = "gta-law"
DEFAULT_OCR_LANGS = "rus+eng"

# Source files the extractor will read. Anything else is not inventoried.
ALLOWED_SUFFIXES = frozenset(
    {".pdf", ".docx", ".doc", ".txt", ".odt", ".xls", ".xlsx"}
)
# Raster sources that only the OCR step can read.
IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".tif", ".tiff"})
OCR_SUFFIXES = frozenset({".pdf"}) | IMAGE_SUFFIXES

# Environment variable that overrides the lookup of each external binary.
BINARY_ENV = {
    "pdftotext": "GTA_PDFTOTEXT",
    "pdftoppm": "GTA_PDFTOPPM",
    "pdfinfo": "GTA_PDFINFO",
    "tesseract": "GTA_TESSERACT",
    "libreoffice": "GTA_LIBREOFFICE",
    "magick": "GTA_MAGICK",
}
BINARY_NAMES = {"libreoffice": ("libreoffice", "soffice")}


class ConfigError(RuntimeError):
    """A required setting is missing or unsafe."""


@dataclass(frozen=True)
class Config:
    """Resolved settings for one run."""

    vault_root: Path
    sources_root: Path | None
    work_root: Path
    logical_prefix: str = DEFAULT_PREFIX
    collection_tag: str = DEFAULT_COLLECTION
    tessdata_dir: Path | None = None
    ocr_languages: str = DEFAULT_OCR_LANGS
    # Interpreter that has MarkItDown installed; None disables MarkItDown.
    markitdown_python: str | None = None
    binaries: Mapping[str, str] | None = None

    def binary(self, name: str) -> str | None:
        """Absolute path of an external tool, or None when it is missing."""
        if self.binaries is not None and name in self.binaries:
            return self.binaries[name] or None
        override = os.environ.get(BINARY_ENV.get(name, ""))
        if override:
            return override if Path(override).is_file() else None
        for candidate in BINARY_NAMES.get(name, (name,)):
            found = shutil.which(candidate)
            if found:
                return found
        return None

    @property
    def extracted_dir(self) -> Path:
        return self.vault_root / "wiki" / "extracted-sources"

    @property
    def runtime_dir(self) -> Path:
        return self.vault_root / ".gta-runtime"

    @property
    def ocr_dir(self) -> Path:
        return self.work_root / "ocr"

    @property
    def recovery_dir(self) -> Path:
        return self.work_root / "recovery"

    def require_sources(self) -> Path:
        if self.sources_root is None:
            raise ConfigError(f"{ENV_SOURCES} is not set")
        return self.sources_root


def from_env(
    env: Mapping[str, str] | None = None,
    *,
    vault: str | Path | None = None,
    sources: str | Path | None = None,
    work: str | Path | None = None,
) -> Config:
    """Build a Config; explicit arguments win over environment variables."""
    source = os.environ if env is None else env
    vault_value = vault or source.get(ENV_VAULT)
    if not vault_value:
        raise ConfigError(f"{ENV_VAULT} is not set (or pass --vault)")
    vault_root = Path(vault_value).expanduser().resolve()
    sources_value = sources or source.get(ENV_SOURCES)
    sources_root = (
        Path(sources_value).expanduser().resolve() if sources_value else None
    )
    work_value = work or source.get(ENV_WORK)
    work_root = (
        Path(work_value).expanduser().resolve()
        if work_value
        else vault_root / ".gta-runtime" / "extraction"
    )
    tessdata = source.get(ENV_TESSDATA)
    python = source.get(ENV_MARKITDOWN_PYTHON)
    if python is None:
        python = _default_python()
    elif python.strip().lower() in {"", "off", "none", "disabled"}:
        python = None
    return Config(
        vault_root=vault_root,
        sources_root=sources_root,
        work_root=work_root,
        logical_prefix=source.get(ENV_PREFIX, DEFAULT_PREFIX).strip("/"),
        collection_tag=source.get(ENV_COLLECTION, DEFAULT_COLLECTION),
        tessdata_dir=Path(tessdata).expanduser() if tessdata else None,
        ocr_languages=source.get(ENV_OCR_LANGS, DEFAULT_OCR_LANGS),
        markitdown_python=python,
    )


def _default_python() -> str | None:
    import sys

    return sys.executable


def resolve_source(cfg: Config, logical: str, *, suffixes=None) -> Path:
    """Map a logical source path to a file inside the sources root.

    Rejects absolute paths, ``..`` segments, wrong prefixes, symlinks and
    anything that resolves outside the sources root.
    """
    root = cfg.require_sources().resolve()
    prefix = cfg.logical_prefix + "/"
    if not logical.startswith(prefix):
        raise ValueError("Unsafe original path: wrong logical prefix")
    relative = Path(logical[len(prefix):])
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("Unsafe original path")
    allowed = ALLOWED_SUFFIXES if suffixes is None else suffixes
    if relative.suffix.lower() not in allowed:
        raise ValueError("Unsafe original path: unsupported suffix")
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Unsafe original path: outside sources root")
    if (root / relative).is_symlink():
        raise ValueError("Unsafe original path: symlink")
    return path
