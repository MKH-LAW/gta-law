"""Proposals and their confirmation; nothing outside the temp copy changes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dashboard import app, vault_runtime
from dashboard.settings import Settings
from dashboard_support import DEMO_VAULT, CSRF, Client, serve, tree_digest

PROPOSAL = {
    "action_id": "ACT-2026-000002",
    "event_type": "candidate_rejected",
    "candidate_document_id": "DOC-2026-000004",
    "comment": "Synthetic test: different matter despite the shared number.",
}


def journal_lines(root: Path) -> list[str]:
    path = root / "registry/control-actions.jsonl"
    return path.read_text("utf-8").splitlines()


def propose(client: Client, body: dict[str, str] | None = None) -> str:
    status, raw, _ = client.request("POST", "/api/actions", body or PROPOSAL)
    assert status == 200, raw
    result = json.loads(raw)
    assert result["canonical_saved"] is False
    return str(result["draft_id"])


def test_proposal_is_saved_outside_the_journal(
    cfg: Settings, client: Client
) -> None:
    before = (cfg.root / "registry/control-actions.jsonl").read_bytes()
    canon = vault_runtime.manifest(cfg.root)
    draft = propose(client)
    assert (cfg.outbox / f"{draft}.json").is_file()
    assert (cfg.root / "registry/control-actions.jsonl").read_bytes() == before
    assert vault_runtime.manifest(cfg.root) == canon
    listing = client.get_json("/api/outbox")
    assert [i["id"] for i in listing["items"]] == [draft]
    assert listing["items"][0]["status"] == "awaiting_review"
    assert listing["confirmation_available"] is True


def test_invalid_proposals_are_rejected(client: Client) -> None:
    def post(body: dict[str, object]) -> int:
        return client.request("POST", "/api/actions", body)[0]

    assert post({"action_id": "ACT-NOPE", "event_type": "reopened"}) == 400
    assert post({**PROPOSAL, "surprise": "x"}) == 400
    assert post({**PROPOSAL, "comment": 5}) == 400
    # Completion needs a supporting document.
    assert post({"action_id": "ACT-2026-000001", "event_type": "completed"}) == 400


def test_writes_need_token_and_local_origin(client: Client) -> None:
    assert client.request("POST", "/api/actions", PROPOSAL, token=None)[0] == 403
    assert client.request("POST", "/api/actions", PROPOSAL, token="wrong")[0] == 403
    assert (
        client.request(
            "POST", "/api/actions", PROPOSAL, origin="https://evil.example"
        )[0]
        == 403
    )
    assert (
        client.request(
            "POST", "/api/actions", PROPOSAL, host="evil.example"
        )[0]
        == 403
    )
    good = f"http://127.0.0.1:{client.port}"
    assert client.request("POST", "/api/actions", PROPOSAL, origin=good)[0] == 200


def test_cancel_marks_the_proposal_and_blocks_confirmation(
    client: Client,
) -> None:
    draft = propose(client)
    assert client.request("POST", "/api/outbox/cancel", {"id": draft})[0] == 200
    digest = client.get_json("/api/outbox")["current_digest"]
    status, body, _ = client.request(
        "POST",
        "/api/outbox/confirm",
        {"id": draft, "confirmed": True, "current_digest": digest},
    )
    assert status == 400
    assert "отменено" in json.loads(body)["reason"]
    assert client.request("POST", "/api/outbox/cancel", {"id": "x"})[0] == 400


def test_confirmation_appends_one_event_to_the_temp_copy_only(
    cfg: Settings, client: Client
) -> None:
    demo_before = tree_digest(DEMO_VAULT)
    canon_before = vault_runtime.manifest(cfg.root)
    lines_before = journal_lines(cfg.root)
    draft = propose(client)
    digest = client.get_json("/api/outbox")["current_digest"]

    status, body, _ = client.request(
        "POST",
        "/api/outbox/confirm",
        {"id": draft, "confirmed": True, "current_digest": digest},
    )
    result = json.loads(body)
    assert status == 200, body
    assert result["canonical_saved"] is True
    assert result["action_id"] == PROPOSAL["action_id"]

    lines_after = journal_lines(cfg.root)
    assert lines_after[: len(lines_before)] == lines_before
    assert len(lines_after) == len(lines_before) + 1
    event = json.loads(lines_after[-1])
    assert event["event_type"] == "candidate_rejected"
    assert event["recorded_by"] == vault_runtime.PROPOSAL_MARKER + draft
    # Only the journal changed among the canonical inputs.
    canon_after = vault_runtime.manifest(cfg.root)
    changed = {k for k in canon_after if canon_after[k] != canon_before.get(k)}
    assert changed == {"registry/control-actions.jsonl"}
    # A backup of the previous journal and the saved status are kept.
    backup = cfg.backups / f"{draft}.jsonl"
    assert backup.read_text("utf-8").splitlines() == lines_before
    saved = json.loads((cfg.outbox / f"{draft}.json").read_text("utf-8"))
    assert saved["status"] == "saved"
    # The graph already reflects the event and is not reported as stale.
    assert client.get_json("/api/status")["stale"] is False
    # The shipped demo vault is untouched.
    assert tree_digest(DEMO_VAULT) == demo_before


def test_confirmation_is_idempotent(cfg: Settings, client: Client) -> None:
    draft = propose(client)
    digest = client.get_json("/api/outbox")["current_digest"]
    body = {"id": draft, "confirmed": True, "current_digest": digest}
    first = json.loads(client.request("POST", "/api/outbox/confirm", body)[1])
    lines = journal_lines(cfg.root)
    again = {**body, "current_digest": client.get_json("/api/outbox")[
        "current_digest"]}
    status, raw, _ = client.request("POST", "/api/outbox/confirm", again)
    second = json.loads(raw)
    assert status == 200
    assert second["already_saved"] is True
    assert second["event_id"] == first["event_id"]
    assert journal_lines(cfg.root) == lines


def test_confirmation_needs_the_flag_and_a_current_digest(
    cfg: Settings, client: Client
) -> None:
    draft = propose(client)
    lines = journal_lines(cfg.root)
    digest = client.get_json("/api/outbox")["current_digest"]
    no_flag = {"id": draft, "current_digest": digest}
    assert client.request("POST", "/api/outbox/confirm", no_flag)[0] == 400
    stale = {"id": draft, "confirmed": True, "current_digest": "stale"}
    status, raw, _ = client.request("POST", "/api/outbox/confirm", stale)
    assert status == 400
    assert "Реестры изменились" in json.loads(raw)["reason"]
    # The vault changed after the page was loaded: the old digest is refused.
    note = cfg.root / "wiki/document-snapshots/DOC-2026-000001.md"
    note.write_text(note.read_text("utf-8") + "\nEdited.\n", "utf-8")
    good_but_old = {"id": draft, "confirmed": True, "current_digest": digest}
    assert client.request("POST", "/api/outbox/confirm", good_but_old)[0] == 400
    assert journal_lines(cfg.root) == lines


def test_read_only_mode_never_confirms(cfg: Settings) -> None:
    read_only = Settings(root=cfg.root, confirm_enabled=False)
    lines = journal_lines(cfg.root)
    for client in serve(read_only):
        listing = client.get_json("/api/outbox")
        assert listing["confirmation_available"] is False
        assert listing["current_digest"] is None
        draft = propose(client)
        status, raw, _ = client.request(
            "POST",
            "/api/outbox/confirm",
            {"id": draft, "confirmed": True, "current_digest": "x"},
        )
        assert status == 400
        assert "только чтения" in json.loads(raw)["reason"]
    assert journal_lines(cfg.root) == lines


def test_digest_and_manifest_track_canonical_files(vault: Path) -> None:
    before = vault_runtime.digest(vault_runtime.manifest(vault))
    journal = vault / "registry/control-actions.jsonl"
    journal.write_text(journal.read_text("utf-8") + "\n", "utf-8")
    assert vault_runtime.digest(vault_runtime.manifest(vault)) != before


def test_page_replacements_fail_loudly_when_the_tools_page_changes(
    cfg: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(app.upstream, "HTML", "<html></html>")
    with pytest.raises(RuntimeError):
        app.make_html(cfg, CSRF)
