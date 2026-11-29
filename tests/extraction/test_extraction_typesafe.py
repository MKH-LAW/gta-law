"""Optional TypeSafe classifier: advisory only, explicit opt-in."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from extraction import typesafe_document_classifier as ts
from extraction.typesafe_document_classifier import (
    DOCUMENT_KIND_CRITERIA,
    TypeSafeClassificationError,
    build_questions,
    classify_text,
)


class FakeResponse:
    def __init__(self, body):
        self.body = body
        self.headers = {"x-request-id": "request-123"}

    def read(self):
        return json.dumps(self.body).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def response(*, kind="complaint", confidence=0.93, evidence=0.96, mixed=0.01):
    probabilities = {**dict.fromkeys(DOCUMENT_KIND_CRITERIA, 0.0),
                     kind: confidence, "unclassified": 1 - confidence}
    if kind == "unclassified":
        probabilities["unclassified"] = confidence
        probabilities["complaint"] = 1 - confidence
    return {
        "model": "test-model",
        "answers": {
            "document_kind": {"type": "choice", "choice": kind,
                              "confidence": confidence, "probabilities": probabilities},
            "enough_evidence": {"type": "noul", "noul": evidence},
            "materially_mixed": {"type": "noul", "noul": mixed},
        },
    }


def test_questions_are_narrow_and_include_a_safe_unclassified_path():
    questions = build_questions()
    assert set(questions) == {"document_kind", "enough_evidence", "materially_mixed"}
    assert "unclassified" in questions["document_kind"]["criteria"]
    assert "untrusted" in questions["document_kind"]["instructions"]


def test_high_confidence_result_is_only_a_review_candidate():
    sent = []

    def opener(request, timeout):
        sent.append(json.loads(request.data))
        assert timeout == 30
        assert request.get_header("Authorization") == "Bearer test-key"
        return FakeResponse(response())

    source = "Жалоба на постановление должностного лица"
    result = classify_text(source, "DOC-1", "test-key", opener=opener)
    assert result.kind == "complaint"
    assert result.recommendation == "candidate_for_human_review"
    assert result.review_required is True
    assert result.source_sha256 == hashlib.sha256(source.encode()).hexdigest()
    assert sent[0]["state"]["document"]["extract"] == source
    assert "DOC-1" not in json.dumps(sent[0]["state"])


def test_ambiguous_result_needs_human_classification():
    result = classify_text(
        "короткий фрагмент", "DOC-2", "k",
        opener=lambda *_a, **_k: FakeResponse(response(confidence=0.70, evidence=0.70, mixed=0.40)),
    )
    assert result.recommendation == "needs_human_classification"
    assert result.review_required is True


def test_unclassified_is_never_a_candidate():
    result = classify_text(
        "text", "DOC-2", "k",
        opener=lambda *_a, **_k: FakeResponse(response(kind="unclassified", confidence=0.99)),
    )
    assert result.recommendation == "needs_human_classification"


@pytest.mark.parametrize(
    "mutate",
    [
        lambda b: b["answers"]["document_kind"].update(choice="invented_kind"),
        lambda b: b["answers"]["document_kind"]["probabilities"].pop("receipt"),
        lambda b: b["answers"]["document_kind"].update(confidence=1.5),
        lambda b: b["answers"]["document_kind"].update(confidence=True),
        lambda b: b["answers"]["materially_mixed"].update(type="choice"),
        lambda b: b.pop("answers"),
    ],
)
def test_inconsistent_provider_responses_are_rejected(mutate):
    body = response()
    mutate(body)
    with pytest.raises(TypeSafeClassificationError):
        classify_text("text", "D", "k", opener=lambda *_a, **_k: FakeResponse(body))


def test_overlong_or_empty_text_is_refused_not_truncated():
    never = lambda *_a, **_k: pytest.fail("must not send")  # noqa: E731
    with pytest.raises(ValueError, match="truncated"):
        classify_text("x" * 50, "D", "k", max_chars=10, opener=never)
    with pytest.raises(ValueError, match="empty"):
        classify_text("  ", "D", "k", opener=never)


def test_catalog_covers_the_closed_kind_vocabulary():
    expected = {"order", "court_ruling", "complaint", "claim", "motion",
                "application", "notice", "receipt"}
    assert expected <= set(DOCUMENT_KIND_CRITERIA)


def test_api_key_comes_from_the_environment(monkeypatch):
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    with pytest.raises(TypeSafeClassificationError):
        ts.get_api_key()
    monkeypatch.setenv("TYPESAFE_API_KEY", "  k  ")
    assert ts.get_api_key() == "k"


def test_cli_refuses_without_explicit_flag_and_never_overwrites(tmp_path: Path, monkeypatch):
    source = tmp_path / "text.txt"
    source.write_text("Fictional text.")
    out = tmp_path / "result.json"
    base = ["--input", str(source), "--document-id", "D", "--output", str(out)]
    with pytest.raises(SystemExit):
        ts.main(base)
    out.write_text("{}")
    with pytest.raises(SystemExit):
        ts.main([*base, "--allow-external-document-text"])
    out.unlink()
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    with pytest.raises(TypeSafeClassificationError):
        ts.main([*base, "--allow-external-document-text"])
    assert not out.exists()
