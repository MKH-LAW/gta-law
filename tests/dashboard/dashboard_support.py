"""Helpers shared by the dashboard tests (no fixtures here)."""

from __future__ import annotations

import hashlib
import http.client
import json
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
DEMO_VAULT = REPO / "examples" / "demo-vault"
for directory in (REPO, REPO / "tools"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from dashboard import app, settings  # noqa: E402

CSRF = "csrf-for-tests"


def tree_digest(root: Path) -> str:
    """Digest of every file (path and bytes) under ``root``."""
    digest = hashlib.sha256()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


class Client:
    """Minimal HTTP client that sends the right Host header."""

    def __init__(self, port: int) -> None:
        self.port = port

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        *,
        token: str | None = CSRF,
        host: str | None = None,
        origin: str | None = None,
    ) -> tuple[int, bytes, dict[str, str]]:
        headers = {
            "Host": host or f"127.0.0.1:{self.port}",
            "Content-Type": "application/json",
        }
        if token:
            headers["X-CSRF-Token"] = token
        if origin:
            headers["Origin"] = origin
        connection = http.client.HTTPConnection("127.0.0.1", self.port)
        payload = json.dumps(body) if body is not None else None
        connection.request(method, path, payload, headers)
        response = connection.getresponse()
        result = (
            response.status,
            response.read(),
            {k.lower(): v for k, v in response.getheaders()},
        )
        connection.close()
        return result

    def get_json(self, path: str) -> Any:
        status, body, _ = self.request("GET", path)
        assert status == 200, (path, status, body[:200])
        return json.loads(body)


def serve(cfg: settings.Settings) -> Iterator[Client]:
    server = app.make_server(cfg, "127.0.0.1", 0, csrf=CSRF)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield Client(server.server_port)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
