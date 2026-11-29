"""Optional evidence search, off unless an adapter command is configured.

The dashboard has no search backend of its own. If the environment variable
``GTA_EVIDENCE_SEARCH_COMMAND`` names a command, a search box appears and
each query runs that command (no shell, 90 s limit):

* stdin: ``{"query": "<text>"}``
* stdout: one JSON object ``{"status": "ok" | "needs_review",
  "retrieval_mode": "...", "retrieval_errors": ["..."],
  "evidence": [{"logical_document_id": "DOC-...", "source_kind":
  "extracted_source", "source_path": "...", "sha256": "...",
  "warnings": ["..."], "passages": [{"line": 1, "quote": "..."}]}]}``

The adapter must be read-only. Whatever it prints is normalised here so the
page never receives unexpected fields. Without the variable the module does
nothing and the endpoint answers "not configured".
"""

from __future__ import annotations

import json
import subprocess
from typing import Any

TIMEOUT_SECONDS = 90
MAX_EVIDENCE = 50
MAX_PASSAGES = 20
MAX_QUOTE = 2000


class SearchUnavailable(RuntimeError):
    """The adapter failed, timed out or printed something unusable."""


def _text(value: Any, limit: int = 500) -> str:
    return value[:limit] if isinstance(value, str) else ""


def normalise(raw: Any) -> dict[str, Any]:
    """Reduce adapter output to the fields the page renders."""
    if not isinstance(raw, dict) or not isinstance(raw.get("evidence"), list):
        raise SearchUnavailable("Adapter output has no evidence list")
    evidence = []
    for item in raw["evidence"][:MAX_EVIDENCE]:
        if not isinstance(item, dict):
            continue
        passages = []
        for passage in (item.get("passages") or [])[:MAX_PASSAGES]:
            if not isinstance(passage, dict):
                continue
            line = passage.get("line")
            passages.append(
                {
                    "line": line if isinstance(line, int) else 0,
                    "quote": _text(passage.get("quote"), MAX_QUOTE),
                }
            )
        warnings = item.get("warnings")
        evidence.append(
            {
                "logical_document_id": _text(item.get("logical_document_id")),
                "document_id": _text(item.get("document_id")),
                "source_kind": _text(item.get("source_kind")),
                "source_path": _text(item.get("source_path")),
                "sha256": _text(item.get("sha256"), 64),
                "warnings": [_text(w) for w in warnings][:10]
                if isinstance(warnings, list)
                else [],
                "passages": passages,
            }
        )
    errors = raw.get("retrieval_errors")
    return {
        "status": "needs_review"
        if raw.get("status") == "needs_review"
        else "ok",
        "retrieval_mode": _text(raw.get("retrieval_mode"), 40),
        "retrieval_errors": [_text(e, 80) for e in errors][:10]
        if isinstance(errors, list)
        else [],
        "evidence": evidence,
    }


def search(command: tuple[str, ...], query: str) -> dict[str, Any]:
    """Run the adapter for one query and return normalised evidence."""
    try:
        result = subprocess.run(
            list(command),
            input=json.dumps({"query": query}, ensure_ascii=False),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
            check=True,
        )
        return normalise(json.loads(result.stdout))
    except (
        OSError,
        subprocess.SubprocessError,
        json.JSONDecodeError,
    ) as exc:
        raise SearchUnavailable(type(exc).__name__) from exc
