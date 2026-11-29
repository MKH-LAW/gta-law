"""Tests for the drafting-skill helper scripts (synthetic data only)."""
from __future__ import annotations

import importlib.util
import pathlib
import zipfile

HERE = pathlib.Path(__file__).parent


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


portal = load("check_portal_text")
docx = load("check_docx_format")


def test_portal_text_passes(tmp_path):
    f = tmp_path / "t.txt"
    f.write_text("Прошу отменить постановление, как незаконное.", "utf-8")
    assert portal.main([str(f)]) == 0


def test_portal_text_flags_forbidden_and_limit(tmp_path, capsys):
    f = tmp_path / "t.txt"
    f.write_text("Постановление № 1 (копия); «текст»", "utf-8")
    assert portal.main([str(f), "--max-chars", "10"]) == 1
    out = capsys.readouterr().out
    assert "over the limit" in out
    assert "forbidden '№'" in out
    assert "forbidden ';'" in out


def test_portal_text_flags_hidden_unicode(tmp_path, capsys):
    f = tmp_path / "t.txt"
    f.write_text("слово​слово  конец", "utf-8")
    assert portal.main([str(f)]) == 1
    out = capsys.readouterr().out
    assert "U+200B" in out and "U+00A0" in out


def _make_docx(path, color_xml):
    body = (
        '<w:document xmlns:w="x"><w:body><w:p><w:r><w:rPr>'
        + color_xml
        + '</w:rPr><w:t>x</w:t></w:r></w:p>'
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
        '<w:pgMar w:top="1134" w:right="850" w:bottom="1134" '
        'w:left="1701"/></w:sectPr></w:body></w:document>'
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("word/document.xml", body)


def test_docx_black_passes(tmp_path):
    p = tmp_path / "a.docx"
    _make_docx(p, '<w:color w:val="000000"/>')
    assert docx.check(str(p)) == 0


def test_docx_theme_colour_fails(tmp_path):
    p = tmp_path / "b.docx"
    _make_docx(p, '<w:color w:val="000000" w:themeColor="text1"/>')
    assert docx.check(str(p)) == 1


def test_docx_blue_fails(tmp_path):
    p = tmp_path / "c.docx"
    _make_docx(p, '<w:color w:val="0563C1"/>')
    assert docx.check(str(p)) == 1
