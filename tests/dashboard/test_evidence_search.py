"""The evidence search is optional and off unless configured."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from dashboard import evidence_search, settings
from dashboard.settings import Settings
from dashboard_support import Client, serve

STUB = """
import json, sys
query = json.load(sys.stdin)["query"]
print(json.dumps({
    "status": "needs_review",
    "retrieval_mode": "lexical",
    "unexpected": "dropped",
    "evidence": [{
        "logical_document_id": "DOC-2026-000001",
        "source_kind": "extracted_source",
        "source_path": "wiki/extracted-sources/0001-enforcement-order-pdf.md",
        "sha256": "ab" * 32,
        "warnings": [],
        "secret_field": "dropped",
        "passages": [{"line": 3, "quote": "echo: " + query}],
    }],
}))
"""


@pytest.fixture
def stub_command(tmp_path: Path) -> tuple[str, ...]:
    script = tmp_path / "adapter.py"
    script.write_text(STUB, encoding="utf-8")
    return (sys.executable, str(script))


def test_off_by_default(client: Client) -> None:
    assert client.get_json("/api/status")["evidence_search"] is False
    status, body, _ = client.request("POST", "/api/search", {"query": "demo"})
    assert status == 404
    assert "не настроен" in json.loads(body)["reason"]


def test_environment_variable_selects_the_adapter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert settings.evidence_command() is None
    monkeypatch.setenv(settings.ENV_EVIDENCE_COMMAND, "python3 -m adapter --x")
    assert settings.evidence_command() == ["python3", "-m", "adapter", "--x"]


def test_configured_adapter_serves_normalised_evidence(
    cfg: Settings, stub_command: tuple[str, ...]
) -> None:
    configured = Settings(root=cfg.root, evidence_command=stub_command)
    for client in serve(configured):
        assert client.get_json("/api/status")["evidence_search"] is True
        page = client.request("GET", "/")[1].decode()
        assert 'id="evidencePanel"' in page
        assert 'name="gta-evidence" content="1"' in page
        status, body, _ = client.request(
            "POST", "/api/search", {"query": "demo number"}
        )
        result = json.loads(body)
        assert status == 200, body
        assert result["status"] == "needs_review"
        assert "unexpected" not in result
        item = result["evidence"][0]
        assert "secret_field" not in item
        assert item["passages"] == [{"line": 3, "quote": "echo: demo number"}]
        assert client.request("POST", "/api/search", {"query": "x"})[0] == 400


def test_broken_adapter_is_reported_not_fatal(cfg: Settings) -> None:
    broken = Settings(
        root=cfg.root, evidence_command=(sys.executable, "-c", "print('no')")
    )
    for client in serve(broken):
        status, _, _ = client.request("POST", "/api/search", {"query": "demo"})
        assert status == 503
        assert client.get_json("/healthz")["ready"] is True


def test_missing_command_is_unavailable(cfg: Settings) -> None:
    with pytest.raises(evidence_search.SearchUnavailable):
        evidence_search.search(("/nonexistent/adapter",), "demo")


@pytest.mark.parametrize("raw", [[], {"evidence": "x"}, {"status": "ok"}])
def test_unusable_output_is_rejected(raw: object) -> None:
    with pytest.raises(evidence_search.SearchUnavailable):
        evidence_search.normalise(raw)
