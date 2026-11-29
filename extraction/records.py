"""Queue record builder and tag validation (pure; no network, no secrets).

A record is the payload the optional Hindsight import queue stores per
document. Source documents stay immutable; every record carries
``review:required`` unless a person has reviewed it.
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any

from .config import DEFAULT_COLLECTION, ENV_COLLECTION

NAMES = frozenset(
    "record doc process chain event collection material case case_uid court"
    " instance ip ip_uid own_number fssp_doc_id submission registration"
    " receipt package kind procedure stage outcome filing_status review"
    " author author_org addressee addressee_org judge subject_person"
    " document_date filed_date received_date event_date relation"
    " related_doc".split()
)


def validate_tags(tags: list[str]) -> list[str]:
    """Return sorted unique tags; reject unknown namespaces or empty values."""
    for tag in tags:
        namespace, sep, value = tag.partition(":")
        if not sep or namespace not in NAMES or not value.strip():
            raise ValueError("Invalid tag namespace or empty value")
    return sorted(set(tags))


def collection_tag_value() -> str:
    return os.environ.get(ENV_COLLECTION, DEFAULT_COLLECTION)


def record(
    doc: str,
    typ: str,
    text: str,
    values: dict[str, Any],
    metadata: dict[str, Any],
    entities: list[str],
    suffix: str = "",
) -> dict[str, Any]:
    """Build one queue record. Dates are never defaulted to the import date."""
    tags = ["record:" + typ, "doc:" + doc, "collection:" + collection_tag_value()]
    for key, value in values.items():
        for item in value if isinstance(value, list) else [value]:
            if item is not None and str(item).strip():
                tags.append(key + ":" + str(item))
    meta = {k: str(v) for k, v in metadata.items()}
    meta["source_document_id"] = doc
    return {
        "document_id": doc + ":" + typ + suffix,
        "content": text,
        "context": (
            f"{typ} record; document {doc}. Statements retain their source"
            " attribution and review status."
        ),
        "tags": validate_tags(tags),
        "metadata": meta,
        "entities": [{"text": e} for e in entities],
        "resolve_entities": False,
        "timestamp": values.get("document_date", "unset"),
        "observation_scopes": [
            [t] for t in tags if t.startswith(("process:", "chain:"))
        ],
    }


def should_skip(state: dict[str, Any], digest_value: str) -> bool:
    """A repeat is skipped only after verified completion of the same hash."""
    return state.get("status") == "completed" and state.get("hash") == digest_value


def digest(item: Any) -> str:
    payload = json.dumps(item, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()
