# Document Relationship Index

Each row is one directed assertion `source -> target`. Rows link canonical
documents, not files. Shared numbers that do not prove causality are context
links (`references`), never `responds_to` or `challenges`.

The graph builder reads only lines that start with `` | `REL- `` and have exactly
nine cells, in this order:

`REL id | Type | Source | Target | Chain ID | Link basis (anchor) | Confidence | Review bucket | Evidence`

The target may be a document, a court-case number, an enforcement proceeding, a
submission or another external reference. Use `none` in the chain column when
there is no chain. Keep rejected and candidate rows. Never reuse an ID for a
different assertion.

## Rows

| Relationship ID | Type | Source document | Target document | Chain ID | Link basis | Confidence | Review bucket | Evidence |
|---|---|---|---|---|---|---|---|---|
<!-- | `REL-2026-000001` | `responds_to` | `[[document-snapshots/DOC-2026-000002]]` | `[[document-snapshots/DOC-2026-000001]]` | `CHAIN-2026-000001` | submission number in the answer text | `confirmed` | `confirmed` | The answer cites the complaint's submission number and decides its demands. | -->
