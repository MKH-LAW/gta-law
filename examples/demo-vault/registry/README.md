# registry/

Structured control layer. JSONL means one valid JSON object per line, no comments,
no trailing commas. Files here are canonical inputs of the graph builder.

| File | Rule |
|---|---|
| `deadlines.jsonl` | One control point per line; `deadline_id` is immutable and unique. |
| `control-actions.jsonl` | Append-only history of decisions. Never edit or delete a line. |
| `deadline-policy.json` | Settings for the deterministic control assessment. |

## deadlines.jsonl

Required fields: `deadline_id`, `title`, `document_ids` (list), `chain_ids`
(list), `deadline_type`, `deadline_status`, `filing_status`, `control_date`,
`calendar_sync_status`, `calendar_event_id`, `needs_review`.

`filing_status` is one of `confirmed`, `presumed`, `not_applicable`, `unknown`.
`presumed` creates a control point but is not proof of filing.

`deadline_status` values the tools recognise: active `planned`, `awaiting_response`,
`pending`, `needs_review`, `manual_review`, `overdue`; finished (terminal) `completed`,
`closed`, `cancelled`, `response_received`; also `interim_response_received` and
`partially_resolved_awaiting_formal_response` (a partial answer, still open). Any
other value is stored as written but is not treated as active or finished. For a
control the tools assess, the status shown is recomputed from the dates.

 `calendar_sync_status:
synced` is allowed only with a real `calendar_event_id`.

Useful optional fields: `filing_date`, `filing_date_override`, `filing_channel`,
`target_authority`, `legal_basis`, `next_action`, `submission_number`,
`control_date_basis`, `control_date_kind` (for example `internal_reminder`),
`deadline_rule`, `deadline_rule_reviewed`, `legal_response_date`,
`response_document_ids`, `notes`.

Example (one line in the real file):

```json
{"deadline_id": "DL-2026-000001", "title": "Complaint to the senior bailiff: check for an answer", "document_ids": ["DOC-2026-000002"], "chain_ids": ["CHAIN-2026-000001"], "deadline_type": "фссп_жалоба", "deadline_status": "awaiting_response", "filing_status": "presumed", "filing_date": "2026-02-01", "control_date": "2026-02-15", "control_date_kind": "internal_control", "target_authority": "Example enforcement office", "next_action": "Open the snapshot and the portal before saying the control date passed.", "calendar_sync_status": "pending", "calendar_event_id": null, "needs_review": true}
```

## control-actions.jsonl

Event types: `created`, `updated`, `candidate_linked`, `candidate_rejected`,
`response_confirmed`, `completed`, `reopened`, `deadline_overridden`.
Required: `event_id`, `action_id`, `event_type`, `recorded_at`, `recorded_by`.
`completed` and `response_confirmed` require `supporting_document_id`;
`candidate_linked` requires `candidate_document_id`. Common fields: `track_type`,
`track_id`, `stage_id`, `action_type`, `state`, `title`, `basis_document_ids`,
`chain_ids`, `deadline_ids`, `due_date`, `due_date_source`, `comment`.

Example (one line):

```json
{"event_id": "EVT-2026-000001", "action_id": "ACT-2026-000001", "event_type": "created", "recorded_at": "2026-02-01T10:00:00+03:00", "recorded_by": "agent", "state": "needs_review", "title": "Watch for the answer to the complaint", "basis_document_ids": ["DOC-2026-000002"], "chain_ids": ["CHAIN-2026-000001"], "deadline_ids": ["DL-2026-000001"], "comment": "Created when the complaint was finalised."}
```

## deadline-policy.json

| Key | Meaning |
|---|---|
| `clock` | `confirmed_filing_only` (default in `templates/vault`): nothing is assumed; the internal clock starts only from a confirmed filing or `filing_date_override`, and generated controls have `filing_status: unknown`. `document_date_as_filing`: opt-in; the document date stands in for the filing date and the filing is `presumed`. The demo vault uses this one as a labelled example. |
| `verified_on`, `review_by` | When the production calendar was last checked against the Government decrees (`calendar_sources`), and when to check again. `statute_references` says whether norm references were verified (shipped: not). |
| `source_date_review_from_year` | Dates before this year need confirmation from the document itself. |
| `historical_review_before_year` | Documents dated before this year get a note that the norm in force at the time must be checked. |
| `calendar_years` | Years with a verified production calendar for working-day arithmetic. |
| `timezone` | Zone in which a legal day is judged. |
| `registration_resets_clock`, `forwarding_closes_control` | Keep `false`: registration or forwarding neither resets the clock nor closes control. |
| `fallback_internal_control` | Internal period used when no external deadline is confirmed. Its result is an internal control reminder, not a statutory deadline. |
