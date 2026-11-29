"""The server starts on a free port and serves the demo vault."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from dashboard import app
from dashboard.settings import Settings
from dashboard_support import DEMO_VAULT, CSRF, Client


def test_starts_on_a_free_port_and_reports_ready(client: Client) -> None:
    assert client.port > 0
    state = client.get_json("/healthz")
    assert state["ready"] is True
    assert state["stale"] is False
    assert state["mode"] == "local"
    assert state["evidence_search"] is False
    assert state["confirmation_available"] is True


def test_two_servers_get_different_ports(cfg: Settings) -> None:
    first = app.make_server(cfg, "127.0.0.1", 0)
    second = app.make_server(cfg, "127.0.0.1", 0)
    try:
        assert first.server_port != second.server_port
    finally:
        first.server_close()
        second.server_close()


def test_dashboard_payload_counts_match_the_demo_vault(
    client: Client,
) -> None:
    payload = client.get_json("/api/dashboard.json")
    snapshots = list((DEMO_VAULT / "wiki/document-snapshots").glob("DOC-*.md"))
    assert len(payload["documents"]) == len(snapshots) == 7
    assert len(payload["chains"]) == 2
    assert len(payload["relations"]) == 6
    assert len(payload["deadlines"]["all"]) == 3
    assert payload["action_stats"]["all"] == 6
    assert payload["action_stats"]["requires_action"] == 4
    assert payload["work_queue"]["total"] == 6
    assert payload["work_queue"]["requires_action"] == 4


def test_main_page_is_the_tools_page_plus_the_workspace_layer(
    client: Client,
) -> None:
    status, body, headers = client.request("GET", "/")
    page = body.decode()
    assert status == 200
    assert headers["content-type"].startswith("text/html")
    assert f'name="csrf-token" content="{CSRF}"' in page
    assert page.index("/deadline_model.js") < page.index("/workspace.js")
    assert "load().catch(() => {" not in page
    assert 'name="gta-evidence" content="0"' in page
    assert 'id="evidencePanel"' not in page
    assert 'id="outboxPanel"' in page
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    "path",
    ["/panels.js", "/panels.css", "/workspace.js", "/workspace.css",
     "/deadline_model.js"],
)
def test_static_assets_are_served(client: Client, path: str) -> None:
    status, body, _ = client.request("GET", path)
    assert status == 200
    assert len(body) > 100


@pytest.mark.parametrize(
    "path", ["/static/../app.py", "/app.py", "/settings.py", "/nope"]
)
def test_other_paths_are_not_served(client: Client, path: str) -> None:
    assert client.request("GET", path)[0] == 404


def test_foreign_host_is_rejected(client: Client) -> None:
    assert client.request("GET", "/", host="malicious.example")[0] == 403
    assert client.request("GET", "/api/dashboard.json", host="evil:80")[0] == 403


def test_document_card_and_source_open_in_the_browser(client: Client) -> None:
    status, body, _ = client.request("GET", "/note?doc=DOC-2026-000001")
    assert status == 200
    assert b"<pre>" in body
    assert b"DOC-2026-000001" in body
    status, blob, headers = client.request("GET", "/source?doc=DOC-2026-000001")
    original = (
        DEMO_VAULT / "raw/sources/demo-case/0001-enforcement-order.pdf"
    ).read_bytes()
    assert status == 200
    assert blob == original
    assert headers["x-source-sha256"] == hashlib.sha256(original).hexdigest()
    assert headers["content-type"] == "application/pdf"
    assert headers["content-disposition"].startswith("inline")


def test_unknown_document_is_404(client: Client) -> None:
    assert client.request("GET", "/note?doc=DOC-0000-000000")[0] == 404
    assert client.request("GET", "/source?doc=../../etc/passwd")[0] == 404


def test_snapshot_path_cannot_leave_the_snapshot_folder(vault: Path) -> None:
    with pytest.raises(ValueError):
        app.safe_note(vault, "../../etc/passwd")
    with pytest.raises(ValueError):
        app.safe_note(vault, "registry/control-actions.jsonl")


def test_refuses_non_loopback_host_without_the_flag(
    vault: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = app.main(["--root", str(vault), "--host", "0.0.0.0"])
    assert code == 2
    assert "non-loopback" in capsys.readouterr().err


def test_refresh_picks_up_a_changed_vault(
    cfg: Settings, client: Client
) -> None:
    note = cfg.root / "wiki/document-snapshots/DOC-2026-000001.md"
    note.write_text(note.read_text("utf-8") + "\nExtra line.\n", "utf-8")
    assert client.get_json("/api/status")["stale"] is True
    status, body, _ = client.request("POST", "/api/refresh", {})
    assert status == 200, body
    assert client.get_json("/api/status")["stale"] is False


def test_post_without_the_token_is_rejected(client: Client) -> None:
    assert client.request("POST", "/api/refresh", {}, token=None)[0] == 403
