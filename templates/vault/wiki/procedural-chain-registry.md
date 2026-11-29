# Procedural Chain Registry

Each row is a standalone chain with a required subject. Several chains can point
back to the same incoming document when several complaints challenge it. A chain
is an operational view, not proof that every member causes every other member.

The graph builder reads the table below (headers matched by name; `Anchor` means
the anchor document, `Number` the anchor number, `Documents` the member `DOC`
ids). It also reads optional `### CHAIN-…` sections with a fenced `yaml` block
(`chain_id`, `chain_subject`, `chain_type`, `anchor_document`, `anchor_number`,
`current_status`, `next_action`, `documents:` list); later blocks add to earlier
ones. Put the escalation ladder for the chain in `Next action`.

## Table

| Chain ID | Subject | Type | Anchor | Number | Status | Documents | Next action | Review flags | Open questions |
|---|---|---|---|---|---|---|---|---|---|
<!-- | `CHAIN-2026-000001` | Complaint against the enforcement order | `иная_цепочка` | `DOC-2026-000001` | 00000/26/00000-ИП | `pending_response` | DOC-2026-000001, DOC-2026-000002 | Check the answer after the control date | none | none | -->
