"""Optional Hindsight HTTP client. OFF by default; needs an explicit opt-in.

Hindsight is a non-canonical retrieval projection. The vault stays the source
of truth. Nothing in this package calls ``api`` unless the operator passes
``--allow-network`` to a CLI (which calls ``allow_network``) and configures
``GTA_HINDSIGHT_URL`` and ``GTA_HINDSIGHT_API_KEY``.

Document text sent here leaves the machine for the configured server, so
configure only a server you operate or trust.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any
from urllib.parse import urlparse

ENV_URL = "GTA_HINDSIGHT_URL"
ENV_BANK = "GTA_HINDSIGHT_BANK"
ENV_KEY = "GTA_HINDSIGHT_API_KEY"
DEFAULT_BANK = "gta-law"

_state = {"allowed": False}


class NetworkNotAllowed(RuntimeError):
    """A Hindsight call was attempted without the explicit opt-in."""


def allow_network() -> None:
    """Called by a CLI after the operator passed ``--allow-network``."""
    _state["allowed"] = True


def disallow_network() -> None:
    _state["allowed"] = False


def bank() -> str:
    return os.environ.get(ENV_BANK, DEFAULT_BANK)


def bank_path(suffix: str) -> str:
    """Path below the base URL for the configured bank, e.g. ``/memories``."""
    return "/" + bank() + suffix


def key() -> str:
    value = os.environ.get(ENV_KEY, "").strip()
    if not value:
        raise RuntimeError(f"{ENV_KEY} is not set")
    return value


def base_url() -> str:
    value = os.environ.get(ENV_URL, "").strip().rstrip("/")
    if urlparse(value).scheme not in {"http", "https"}:
        raise RuntimeError(f"{ENV_URL} must be an http(s) URL")
    return value


def api(
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: int = 90,
) -> Any:
    """Call the Hindsight API. Curation holds apply before anything else."""
    if method == "POST" and path.endswith("/memories"):
        from .curation import assert_items

        assert_items((payload or {}).get("items", []))
    if not _state["allowed"]:
        raise NetworkNotAllowed(
            "Hindsight access is off; pass --allow-network to enable it"
        )
    body = (
        json.dumps(payload, ensure_ascii=False).encode()
        if payload is not None
        else None
    )
    request = urllib.request.Request(
        base_url() + path,
        data=body,
        method=method,
        headers={
            "Authorization": "Bearer " + key(),
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
        return json.load(response)
