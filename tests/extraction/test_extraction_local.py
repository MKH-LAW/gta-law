"""Extraction statuses and local-source safety (fictional fixtures)."""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest
from conftest import LONG_TEXT, requires_poppler, write_docx, write_pdf
from extraction import local_source_extraction as lse
from extraction import status as st
from extraction.config import Config, ConfigError, from_env, resolve_source

PREFIX = "raw/sources"


def logical(name: str) -> str:
    return f"{PREFIX}/{name}"


def test_long_text_file_is_ok(cfg: Config) -> None:
    (cfg.sources_root / "notice.txt").write_text(LONG_TEXT, encoding="utf-8")
    result = lse.extract_logical(cfg, logical("notice.txt"))
    assert result["status"] == st.OK
    assert st.is_successful_read(result)
    assert result["extraction_method"] == "builtin_text"
    assert len(result["sha256"]) == 64


def test_short_text_is_partial_not_success(cfg: Config) -> None:
    (cfg.sources_root / "short.txt").write_text("Too short.", encoding="utf-8")
    result = lse.extract_logical(cfg, logical("short.txt"))
    assert result["status"] == st.PARTIAL
    assert not st.is_successful_read(result)
    assert any(w.startswith("short_text") for w in result["warnings"])


def test_empty_text_file_is_empty(cfg: Config) -> None:
    (cfg.sources_root / "blank.txt").write_text("  \n\n", encoding="utf-8")
    result = lse.extract_logical(cfg, logical("blank.txt"))
    assert result["status"] == st.EMPTY
    assert result["text"] == ""
    assert not st.is_successful_read(result)


def test_replacement_characters_demote_to_partial(cfg: Config) -> None:
    garbled = "Fictional text ��� " * 40
    (cfg.sources_root / "garbled.txt").write_text(garbled, encoding="utf-8")
    result = lse.extract_logical(cfg, logical("garbled.txt"))
    assert result["status"] == st.PARTIAL
    assert "replacement_characters" in result["warnings"]


def test_cp1251_text_is_flagged_as_guessed(cfg: Config) -> None:
    text = ("Вымышленное уведомление о заседании. " * 10).encode("cp1251")
    (cfg.sources_root / "legacy.txt").write_bytes(text)
    result = lse.extract_logical(cfg, logical("legacy.txt"))
    assert result["status"] == st.PARTIAL
    assert "encoding_guessed_cp1251" in result["warnings"]


def test_docx_text_is_read_without_external_tools(cfg: Config) -> None:
    write_docx(cfg.sources_root / "letter.docx", [LONG_TEXT, "Second paragraph."])
    result = lse.extract_logical(cfg, logical("letter.docx"))
    assert result["status"] == st.OK
    assert result["extraction_method"] == "builtin_docx_fallback"
    assert "Second paragraph." in result["text"]


def test_corrupt_docx_is_failed(cfg: Config) -> None:
    (cfg.sources_root / "broken.docx").write_bytes(b"not a zip archive")
    result = lse.extract_logical(cfg, logical("broken.docx"))
    assert result["status"] == st.FAILED
    assert not st.is_successful_read(result)


def test_docx_with_dtd_is_refused(cfg: Config) -> None:
    import zipfile

    path = cfg.sources_root / "evil.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><x/>',
        )
    result = lse.extract_logical(cfg, logical("evil.docx"))
    assert result["status"] == st.FAILED


def test_unsupported_suffix_and_lock_file(cfg: Config) -> None:
    assert lse.convert_file(cfg, Path("archive.zip"))["status"] == st.UNSUPPORTED
    lock = lse.extract_logical(cfg, logical("~$letter.docx"))
    assert lock["status"] == st.UNSUPPORTED
    assert lock["warnings"] == ["office_lock_file"]


def test_image_is_needs_ocr_without_conversion(cfg: Config) -> None:
    result = lse.convert_file(cfg, Path("scan.JPG"))
    assert result["status"] == st.NEEDS_OCR
    assert result["text"] == ""


@requires_poppler
def test_text_layer_pdf_is_ok(cfg: Config) -> None:
    write_pdf(cfg.sources_root / "order.pdf", [LONG_TEXT[:150]])
    result = lse.extract_logical(cfg, logical("order.pdf"))
    assert result["status"] == st.OK
    assert result["extraction_method"] == "pdftotext_fallback"
    assert "Fictional notice" in result["text"]


@requires_poppler
def test_pdf_without_text_layer_is_needs_ocr(cfg: Config) -> None:
    write_pdf(cfg.sources_root / "scan.pdf", [""])
    result = lse.extract_logical(cfg, logical("scan.pdf"))
    assert result["status"] == st.NEEDS_OCR
    assert result["text"] == ""
    assert not st.is_successful_read(result)


def test_pdf_without_pdftotext_is_converter_missing(cfg: Config) -> None:
    write_pdf(cfg.sources_root / "order.pdf", [LONG_TEXT[:150]])
    no_tools = Config(
        vault_root=cfg.vault_root,
        sources_root=cfg.sources_root,
        work_root=cfg.work_root,
        markitdown_python=None,
        binaries={"pdftotext": ""},
    )
    result = lse.extract_logical(no_tools, logical("order.pdf"))
    assert result["status"] == st.CONVERTER_MISSING
    assert not st.is_successful_read(result)


def test_doc_without_libreoffice_is_converter_missing(cfg: Config) -> None:
    (cfg.sources_root / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0 fictional")
    no_tools = Config(
        vault_root=cfg.vault_root,
        sources_root=cfg.sources_root,
        work_root=cfg.work_root,
        markitdown_python=None,
        binaries={"libreoffice": ""},
    )
    result = lse.extract_logical(no_tools, logical("old.doc"))
    assert result["status"] == st.CONVERTER_MISSING


def test_libreoffice_command_wiring_with_a_stand_in(
    cfg: Config, tmp_path: Path
) -> None:
    """A stand-in 'libreoffice' proves the command line and output pickup."""
    fake = tmp_path / "fake-office"
    fake.write_text(
        "#!/usr/bin/env python3\n"  # a shebang cannot hold a path with spaces
        "import sys, pathlib\n"
        "args = sys.argv[1:]\n"
        "out = pathlib.Path(args[args.index('--outdir') + 1])\n"
        "src = pathlib.Path(args[-1])\n"
        "assert '--headless' in args and 'txt:Text' in args\n"
        f"(out / (src.stem + '.txt')).write_text({LONG_TEXT!r})\n"
    )
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    (cfg.sources_root / "old.odt").write_bytes(b"fictional odt bytes")
    with_fake = Config(
        vault_root=cfg.vault_root,
        sources_root=cfg.sources_root,
        work_root=cfg.work_root,
        markitdown_python=None,
        binaries={"libreoffice": str(fake)},
    )
    result = lse.extract_logical(with_fake, logical("old.odt"))
    assert result["status"] == st.OK
    assert result["extraction_method"] == "libreoffice_fallback"


def test_markitdown_path_when_installed(cfg: Config) -> None:
    pytest.importorskip("markitdown")
    (cfg.sources_root / "notice.txt").write_text(LONG_TEXT, encoding="utf-8")
    with_md = Config(
        vault_root=cfg.vault_root,
        sources_root=cfg.sources_root,
        work_root=cfg.work_root,
        markitdown_python=sys.executable,
    )
    result = lse.extract_logical(with_md, logical("notice.txt"))
    assert result["status"] == st.OK
    assert result["extraction_method"] == "markitdown"


def _failing_markitdown(tmp_path: Path) -> str:
    """A stand-in interpreter whose MarkItDown always crashes."""
    script = tmp_path / "failing-python"
    script.write_text(
        '#!/bin/sh\necho \'{"text": "", "extract_error": "MarkItDownException"}\'\n'
    )
    script.chmod(0o755)
    return str(script)


def test_docx_survives_a_crashing_markitdown(cfg: Config, tmp_path: Path) -> None:
    """MarkItDown 0.1.9 failed on every .docx; the built-in reader covers it."""
    write_docx(cfg.sources_root / "letter.docx", [LONG_TEXT])
    broken = Config(
        vault_root=cfg.vault_root,
        sources_root=cfg.sources_root,
        work_root=cfg.work_root,
        markitdown_python=_failing_markitdown(tmp_path),
    )
    result = lse.extract_logical(broken, logical("letter.docx"))
    assert result["status"] == st.OK
    assert result["extraction_method"] == "builtin_docx_fallback"
    assert "markitdown_error_fallback_used" in result["warnings"]
    assert {"method": "markitdown", "outcome": "error:MarkItDownException"} in (
        result["attempts"]
    )


def test_crashing_markitdown_on_unreadable_docx_is_failed(
    cfg: Config, tmp_path: Path
) -> None:
    (cfg.sources_root / "broken.docx").write_bytes(b"not a zip archive")
    broken = Config(
        vault_root=cfg.vault_root,
        sources_root=cfg.sources_root,
        work_root=cfg.work_root,
        markitdown_python=_failing_markitdown(tmp_path),
    )
    result = lse.extract_logical(broken, logical("broken.docx"))
    assert result["status"] == st.FAILED
    assert result["text"] == ""


def test_inventory_skips_locks_symlinks_and_other_suffixes(cfg: Config) -> None:
    root = cfg.sources_root
    (root / "keep.txt").write_text(LONG_TEXT)
    (root / "~$lock.docx").write_bytes(b"x")
    (root / "photo.jpg").write_bytes(b"x")
    (root / "sub").mkdir()
    (root / "sub" / "nested.pdf").write_bytes(b"%PDF")
    outside = cfg.vault_root / "secret.txt"
    outside.write_text("outside")
    os.symlink(outside, root / "link.txt")
    paths = [item["path"] for item in lse.inventory(cfg)]
    assert paths == [logical("keep.txt"), logical("sub/nested.pdf")]


@pytest.mark.parametrize(
    "bad",
    [
        "raw/other/x.txt",
        "raw/sources/../x.txt",
        "raw/sources//etc/x.txt",
        "raw/sources/x.exe",
        "/etc/passwd",
    ],
)
def test_resolve_source_rejects_unsafe_paths(cfg: Config, bad: str) -> None:
    with pytest.raises(ValueError):
        resolve_source(cfg, bad)


def test_resolve_source_rejects_symlink_escape(cfg: Config) -> None:
    outside = cfg.vault_root / "secret.txt"
    outside.write_text("outside")
    os.symlink(outside, cfg.sources_root / "link.txt")
    with pytest.raises(ValueError):
        resolve_source(cfg, logical("link.txt"))
    os.symlink(cfg.vault_root, cfg.sources_root / "dir")
    with pytest.raises(ValueError):
        resolve_source(cfg, logical("dir/secret.txt"))


def test_fetch_enforces_size_bound(cfg: Config, monkeypatch) -> None:
    (cfg.sources_root / "big.txt").write_text(LONG_TEXT)
    monkeypatch.setattr(lse, "MAX_SOURCE_BYTES", 10)
    with pytest.raises(ValueError, match="size bound"):
        lse.fetch(cfg, logical("big.txt"))


def test_fetch_detects_change_during_read(cfg: Config, monkeypatch) -> None:
    target = cfg.sources_root / "moving.txt"
    target.write_text(LONG_TEXT)
    original = Path.read_bytes

    def touching(self: Path) -> bytes:
        data = original(self)
        if self.name == "moving.txt":
            stat_before = self.stat()
            os.utime(self, ns=(stat_before.st_atime_ns, stat_before.st_mtime_ns + 5))
        return data

    monkeypatch.setattr(Path, "read_bytes", touching)
    with pytest.raises(RuntimeError, match="changed during read"):
        lse.fetch(cfg, logical("moving.txt"))


def test_snapshot_writes_only_successful_reads(cfg: Config) -> None:
    root = cfg.sources_root
    (root / "good.txt").write_text(LONG_TEXT)
    (root / "short.txt").write_text("Too short.")
    (root / "blank.txt").write_text("")
    wanted = [logical(n) for n in ("good.txt", "short.txt", "blank.txt")]
    items = lse.snapshot(cfg, {"extract": wanted})
    by_name = {Path(i["path"]).name: i for i in items}
    assert by_name["good.txt"]["status"] == st.OK
    assert by_name["short.txt"]["status"] == st.PARTIAL
    assert by_name["blank.txt"]["status"] == st.EMPTY
    assert "text" not in by_name["short.txt"]
    written = sorted(p.name for p in cfg.extracted_dir.glob("*.md"))
    assert len(written) == 1
    sidecar = next(cfg.extracted_dir.glob("*.json"))
    assert "text" not in json.loads(sidecar.read_text())
    assert (cfg.runtime_dir / "source-inventory.json").is_file()
    # A second run never replaces an existing derivative.
    first = next(cfg.extracted_dir.glob("*.md"))
    first.write_text("edited by a person")
    lse.snapshot(cfg, {"extract": wanted})
    assert first.read_text() == "edited by a person"


def test_sources_are_never_modified(cfg: Config) -> None:
    path = cfg.sources_root / "notice.txt"
    path.write_text(LONG_TEXT)
    before = (path.read_bytes(), path.stat().st_mtime_ns)
    lse.snapshot(cfg, {"extract": [logical("notice.txt")]})
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before
    assert sorted(p.name for p in cfg.sources_root.iterdir()) == ["notice.txt"]


def test_from_env_requires_vault_and_honours_overrides(tmp_path: Path) -> None:
    with pytest.raises(ConfigError):
        from_env({})
    cfg = from_env(
        {
            "GTA_VAULT_ROOT": str(tmp_path / "v"),
            "GTA_SOURCES_ROOT": str(tmp_path / "s"),
            "GTA_SOURCES_LOGICAL_PREFIX": "/raw/files/",
            "GTA_MARKITDOWN_PYTHON": "off",
        }
    )
    assert cfg.logical_prefix == "raw/files"
    assert cfg.markitdown_python is None
    assert cfg.work_root == (tmp_path / "v").resolve() / ".gta-runtime" / "extraction"
    with pytest.raises(ConfigError):
        Config(
            vault_root=tmp_path, sources_root=None, work_root=tmp_path
        ).require_sources()


def test_status_helper_accepts_only_ok() -> None:
    for name in st.ALL:
        assert st.is_successful_read(name) == (name == "ok")
        assert st.is_successful_read({"status": name}) == (name == "ok")
