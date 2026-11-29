"""Evidence-first source search, both backends (fictional fixtures)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from extraction.config import Config
from extraction.hindsight_client import NetworkNotAllowed, api
from extraction.source_search import (
    LocalSourceSearch,
    SourceSearch,
    conflicts,
    identifiers,
    render,
    windows,
)

COLLECTION = "collection:gta-law"


def test_case_spelling_variants_normalize_without_merging_numbers():
    assert identifiers("Ма-0111/2030 02а-0222/2030") == {"ма-111/2030", "2а-222/2030"}
    assert identifiers("Ма-0111/2030") != identifiers("Ма-0333/2030")


def test_same_text_does_not_merge_distinct_court_uids():
    text = "99RS0001-02-2030-000001-11 99RS0001-02-2030-000002-22"
    assert len(identifiers(text)) == 2


def test_exact_quotes_and_offsets_survive_pdf_line_breaks():
    text = "Начало\n\nЖалоба 555000111\nна постановление 99001/30/0000123.\n\nКонец"
    found = windows(text, "жалоба 555000111 постановление")
    assert found
    for passage in found:
        assert passage["quote"] == text[passage["start"]:passage["end"]]


def test_long_sources_keep_exact_slices():
    text = ("Другая строка.\n" * 300) + "Жалоба 555000111\n"
    found = windows(text, "жалоба 555000111")
    assert any("555000111" in x["quote"] for x in found)
    assert all(x["quote"] == text[x["start"]:x["end"]] for x in found)


def test_natural_date_finds_numeric_receipt_field():
    text = "Квитанция об отправке\n\nДата отправки\n\n18.07.2030\n\nНомер\n\n991234567"
    found = windows(text, "Квитанция об отправке 18 июля")
    assert any("18.07.2030" in x["quote"] for x in found)


def test_ambiguous_number_role_is_warned_not_corrected():
    text = (
        'registration_number: "99001/30/0000123"\n\n'
        "Жалоба на постановление № 99001/30/0000123"
    )
    assert conflicts(text, "registry")[0]["status"] == "requires_source_review"
    assert conflicts(text, "extracted_source") == []
    own = "registration_number: 99001/30/0000123\nПостановление № 99001/30/0000123"
    assert conflicts(own, "registry") == []


def transport(text="Жалоба 555000111 оспаривает постановление № 99001/30/0000123.", tags=None):
    tags = tags or [COLLECTION, "doc:DOC-1", "record:source"]

    def call(method, path, payload=None):
        if path.endswith("/memories/recall"):
            assert payload["tags_match"] == "all_strict"
            return {"results": [{"document_id": "DOC-1:source", "tags": tags,
                                 "text": "FABRICATED REGISTRATION NUMBER"}]}
        if "?" in path:
            return {"items": [], "total": 0}
        return {"id": "DOC-1:source", "tags": tags, "original_text": text,
                "document_metadata": {}}

    return call


def test_generated_fact_is_never_answer_evidence():
    result = SourceSearch(transport()).search("Жалоба 555000111")
    assert result["status"] == "evidence_found"
    assert "FABRICATED" not in render(result)
    assert result["evidence"][0]["verification"] == "quote_matches_stored_text_only"


def test_unmatched_identifier_does_not_return_nearby_document():
    result = SourceSearch(transport()).search("Жалоба 99999999999999")
    assert result["status"] == "needs_review"
    assert result["evidence"] == []
    assert "не означает отсутствия" in render(result)


def test_index_tags_never_prove_case_membership():
    result = SourceSearch(transport()).search("Жалоба 555000111")
    assert result["evidence"][0]["case_membership"] == "not_inferred_from_index_tags"


def test_scope_violation_is_rejected():
    result = SourceSearch(transport(tags=["record:source"])).search("Жалоба 555000111")
    assert result["evidence"] == []
    assert "recall_scope_violation" in result["retrieval_errors"]


def test_missing_text_does_not_fall_back_to_a_fact():
    result = SourceSearch(transport(text="")).search("Жалоба 555000111")
    assert result["evidence"] == []
    assert "missing_source_text" in result["retrieval_errors"]


def test_registry_does_not_become_original():
    tags = [COLLECTION, "doc:DOC-1", "record:registry"]
    result = SourceSearch(transport(tags=tags)).search("Жалоба 555000111")
    assert result["evidence"][0]["source_kind"] == "registry"
    assert "Производная карточка" in render(result)


def test_known_bad_registry_is_not_used_as_evidence():
    tags = [COLLECTION, "doc:DOC-1", "record:registry"]
    rules = {"relations": {"REL-2030-000001": {}}, "blocked_documents": []}
    t = transport(text="REL-2030-000001 жалоба 555000111", tags=tags)
    result = SourceSearch(t, curation_policy=rules).search("Жалоба 555000111")
    assert result["evidence"] == []
    assert "curation_hold" in result["retrieval_errors"]


def test_hindsight_api_refuses_without_opt_in_and_before_credentials(monkeypatch):
    monkeypatch.delenv("GTA_HINDSIGHT_API_KEY", raising=False)
    with pytest.raises(NetworkNotAllowed):
        api("GET", "/gta-law/documents/x")
    rules = {"relations": {"REL-2030-000001": {}}, "blocked_documents": []}
    monkeypatch.setattr("extraction.curation.policy", lambda *_: rules)
    with pytest.raises(ValueError, match="Curation hold"):
        api("POST", "/gta-law/memories", {"items": [{"document_id": "b", "content": "REL-2030-000001"}]})


# --- local backend ---------------------------------------------------------

@pytest.fixture
def stored(cfg: Config) -> Config:
    extracted = cfg.extracted_dir
    extracted.mkdir(parents=True)
    text = (
        "Уведомление о заседании.\n\nДело 2а-222/2030 назначено на 05.03.2030.\n\n"
        "Судья вынес определение по заявлению 555000111."
    )
    (extracted / "abc-123.md").write_text(text, encoding="utf-8")
    (extracted / "abc-123.json").write_text(json.dumps({"path": "raw/sources/notice.pdf"}))
    snapshots = cfg.vault_root / "wiki" / "document-snapshots"
    snapshots.mkdir(parents=True)
    (snapshots / "DOC-2030-000001.md").write_text(
        "document_kind: notice\n\nКарточка: дело 2а-222/2030, заседание 05.03.2030.\n",
        encoding="utf-8",
    )
    return cfg


def test_local_search_returns_verbatim_quotes_and_layers(stored: Config):
    result = LocalSourceSearch(stored).search("Дело 2а-0222/2030 заседание")
    assert result["status"] == "evidence_found"
    kinds = [e["source_kind"] for e in result["evidence"]]
    assert kinds == ["extracted_source", "registry"]
    extracted = result["evidence"][0]
    assert extracted["source_path"] == "raw/sources/notice.pdf"
    text = (stored.extracted_dir / "abc-123.md").read_text(encoding="utf-8")
    for passage in extracted["passages"]:
        assert passage["quote"] == text[passage["start"]:passage["end"]]
    assert extracted["verification"] == "quote_matches_stored_text_only"
    assert "юридический вывод автоматически не сформирован" in render(result)


def test_local_search_unknown_number_finds_nothing(stored: Config):
    result = LocalSourceSearch(stored).search("Дело 2а-999999/2099")
    assert result["evidence"] == []
    assert result["status"] == "needs_review"
    assert result["uncovered_identifiers"] == ["2а-999999/2099"]
    assert "не означает отсутствия" in render(result)


def test_local_search_applies_curation_holds(stored: Config):
    rules = {"relations": {}, "blocked_documents": [],
             "blocked_records": ["abc-123"]}
    result = LocalSourceSearch(stored, curation_policy=rules).search("Дело 2а-222/2030")
    assert [e["document_id"] for e in result["evidence"]] == ["DOC-2030-000001"]
    assert "curation_hold" in result["retrieval_errors"]
    assert result["status"] == "needs_review"


def test_local_search_over_empty_vault_is_empty(cfg: Config):
    result = LocalSourceSearch(cfg).search("Дело 2а-222/2030")
    assert result["evidence"] == []
    assert result["status"] == "needs_review"


def test_local_search_requires_a_question(cfg: Config):
    with pytest.raises(ValueError):
        LocalSourceSearch(cfg).search("   ")


def test_cli_hindsight_mode_needs_explicit_flag(tmp_path: Path):
    from extraction import source_search

    with pytest.raises(SystemExit) as exit_info:
        source_search.main(["query", "--vault", str(tmp_path), "--hindsight"])
    assert exit_info.value.code == 2
