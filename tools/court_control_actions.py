#!/usr/bin/env python3
"""Append-only operational control-action journal helpers."""

from __future__ import annotations

import datetime as dt
import json
import re
import tempfile
from pathlib import Path
from typing import Any, Iterable


EVENT_TYPES = frozenset(
    {
        "created",
        "updated",
        "candidate_linked",
        "candidate_rejected",
        "response_confirmed",
        "completed",
        "reopened",
        "deadline_overridden",
    }
)
COMPLETION_EVENTS = frozenset({"completed", "response_confirmed"})
LIST_FIELDS = ("basis_document_ids", "chain_ids", "deadline_ids")
EVENT_FIELDS = (
    "event_id",
    "action_id",
    "event_type",
    "recorded_at",
    "recorded_by",
    "track_type",
    "track_id",
    "stage_id",
    "parent_stage_id",
    "action_type",
    "state",
    "title",
    "supporting_document_id",
    "candidate_document_id",
    "due_date",
    "due_date_source",
    "route_from",
    "route_to",
    "court_name",
    "case_number",
    "procedural_instance",
    "comment",
)
ACTION_FIELDS = (
    "action_id",
    "track_type",
    "track_id",
    "stage_id",
    "parent_stage_id",
    "action_type",
    "state",
    "title",
    "basis_document_ids",
    "chain_ids",
    "deadline_ids",
    "supporting_document_id",
    "candidate_document_id",
    "due_date",
    "due_date_source",
    "route_from",
    "route_to",
    "court_name",
    "case_number",
    "procedural_instance",
    "needs_review",
    "updated_at",
    "source_event_id",
)


def clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def string_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        return [clean_text(value)] if clean_text(value) else []
    if isinstance(value, (list, tuple, set)):
        return [clean_text(item) for item in value if clean_text(item)]
    raise ValueError("list field must be a string list")


def normalize_event(raw: dict[str, Any]) -> dict[str, Any]:
    event = {key: clean_text(raw.get(key, "")) for key in EVENT_FIELDS}
    for key in LIST_FIELDS:
        event[key] = string_list(raw.get(key))
    event_type = event["event_type"]
    if event_type not in EVENT_TYPES:
        raise ValueError("unsupported event_type")
    if not event["event_id"]:
        raise ValueError("event_id is required")
    if not event["action_id"]:
        raise ValueError("action_id is required")
    if event_type in COMPLETION_EVENTS and not event["supporting_document_id"]:
        raise ValueError("supporting_document_id is required")
    if event_type == "candidate_linked" and not event["candidate_document_id"]:
        raise ValueError("candidate_document_id is required")
    if event_type in {"created", "updated"} and not event["recorded_at"]:
        raise ValueError("recorded_at is required")
    return event


def empty_action(action_id: str) -> dict[str, Any]:
    action = {key: "" for key in ACTION_FIELDS}
    action["action_id"] = clean_text(action_id)
    action["track_type"] = "unclassified"
    action["state"] = "needs_review"
    action["basis_document_ids"] = []
    action["chain_ids"] = []
    action["deadline_ids"] = []
    action["needs_review"] = False
    return action


def first_or(values: Iterable[str], fallback: str) -> str:
    for value in values:
        if value:
            return value
    return fallback


def default_action(deadline: dict[str, Any]) -> dict[str, Any]:
    deadline_id = clean_text(deadline["deadline_id"])
    chain_ids = string_list(deadline.get("chain_ids"))
    document_ids = string_list(deadline.get("document_ids"))
    needs_review = bool(deadline.get("needs_review", False))
    deadline_status = clean_text(deadline.get("deadline_status") or "planned")
    return {
        "action_id": "ACT-DEADLINE-" + deadline_id,
        "track_type": "unclassified",
        "track_id": first_or(chain_ids, deadline_id),
        "stage_id": deadline_id,
        "parent_stage_id": "",
        "action_type": "control_deadline",
        "state": deadline_status,
        "title": clean_text(deadline.get("title") or deadline_id),
        "basis_document_ids": document_ids,
        "chain_ids": chain_ids,
        "deadline_ids": [deadline_id],
        "supporting_document_id": "",
        "candidate_document_id": "",
        "due_date": clean_text(deadline.get("control_date")),
        "due_date_source": "Контрольная дата реестра; не обязательно дата из документа",
        "route_from": "",
        "route_to": clean_text(deadline.get("target_authority")),
        "court_name": "",
        "case_number": "",
        "procedural_instance": "",
        "needs_review": needs_review,
        "updated_at": "",
        "source_event_id": "",
    }


def _merge_lists(existing: list[str], incoming: list[str]) -> list[str]:
    merged = list(existing)
    for item in incoming:
        if item not in merged:
            merged.append(item)
    return merged


def apply_event(action: dict[str, Any], event: dict[str, Any]) -> None:
    for key in (
        "track_type",
        "track_id",
        "stage_id",
        "parent_stage_id",
        "action_type",
        "title",
        "due_date",
        "due_date_source",
        "route_from",
        "route_to",
        "court_name",
        "case_number",
        "procedural_instance",
    ):
        if event.get(key):
            action[key] = event[key]
    for key in LIST_FIELDS:
        if event.get(key):
            action[key] = _merge_lists(list(action.get(key) or []), list(event[key]))
    if event["event_type"] == "candidate_linked":
        action["candidate_document_id"] = event["candidate_document_id"]
        action["state"] = "candidate_response_review"
    elif event["event_type"] == "candidate_rejected":
        action["candidate_document_id"] = ""
        action["state"] = "awaiting_response"
    elif event["event_type"] == "response_confirmed":
        action["supporting_document_id"] = event["supporting_document_id"]
        action["candidate_document_id"] = ""
        action["state"] = "needs_decision"
    elif event["event_type"] == "completed":
        action["supporting_document_id"] = event["supporting_document_id"]
        action["state"] = "completed"
    elif event["event_type"] == "reopened":
        action["state"] = event.get("state") or "needs_decision"
        # The evidence remains in the journal; it must not auto-close a
        # deliberately reopened control in the current projection.
        action['supporting_document_id'] = ''
        action['candidate_document_id'] = ''
    else:
        if event.get("state"):
            action["state"] = event["state"]
    if event.get("recorded_at"):
        action["updated_at"] = event["recorded_at"]
    action["source_event_id"] = event["event_id"]
    if action.get("state") in {"needs_review", "candidate_response_review"}:
        action["needs_review"] = True


def fold_events(
    events: list[dict[str, Any]], defaults: Iterable[dict[str, Any]] = ()
) -> dict[str, dict[str, Any]]:
    current = {row["action_id"]: dict(row) for row in defaults}
    for action in current.values():
        for key in LIST_FIELDS:
            action[key] = list(action.get(key) or [])
    for event in sorted(events, key=lambda row: (row["recorded_at"], row["event_id"])):
        normalized = normalize_event(event)
        action = current.setdefault(normalized["action_id"], empty_action(normalized["action_id"]))
        apply_event(action, normalized)
    return current


def read_events(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    events: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSONL control action at {path}:{line_number}") from exc
        event = normalize_event(raw)
        event["_source_path"] = path.as_posix()
        event["_source_line"] = line_number
        events.append(event)
    return events


def next_identifier(events: Iterable[dict[str, Any]], prefix: str, now: dt.datetime) -> str:
    year = now.strftime("%Y")
    pattern = re.compile(rf"^{re.escape(prefix)}-{year}-(\d{{6}})$")
    highest = 0
    key = "event_id" if prefix.startswith("ACTEV") else "action_id"
    for event in events:
        match = pattern.match(clean_text(event.get(key)))
        if match:
            highest = max(highest, int(match.group(1)))
    return f"{prefix}-{year}-{highest + 1:06d}"


def write_staged_append(path: Path, event: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    fd, temp_name = tempfile.mkstemp(prefix=path.name, suffix=".pending", dir=path.parent)
    staged = Path(temp_name)
    try:
        with open(fd, "w", encoding="utf-8") as handle:
            if existing:
                handle.write(existing)
                if not existing.endswith("\n"):
                    handle.write("\n")
            handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True))
            handle.write("\n")
        return staged
    except Exception:
        staged.unlink(missing_ok=True)
        raise


def prepare_dashboard_event(raw: dict[str, Any], con: Any, now: dt.datetime) -> dict[str, Any]:
    event = dict(raw)
    existing_events = []
    event.setdefault("event_id", next_identifier(existing_events, "ACTEV", now))
    event.setdefault("recorded_at", now.isoformat(timespec="seconds"))
    event.setdefault("recorded_by", "dashboard")
    event.setdefault("event_type", clean_text(raw.get("event_type")))
    event.setdefault("action_id", clean_text(raw.get("action_id")))
    normalized = normalize_event(event)

    action = con.execute(
        "SELECT action_id FROM control_actions WHERE action_id = ?", (normalized["action_id"],)
    ).fetchone()
    if not action:
        raise LookupError("unknown action")
    for key in ("supporting_document_id", "candidate_document_id"):
        doc_id = normalized.get(key)
        if doc_id:
            row = con.execute("SELECT document_id FROM documents WHERE document_id = ?", (doc_id,)).fetchone()
            if not row:
                raise LookupError("unknown document")
    return normalized
