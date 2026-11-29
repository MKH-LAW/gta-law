# Document Relationship Index

Demo vault. One row is one directed assertion `source -> target`. Three things to
notice:

- `REL-2026-000002` is a real `responds_to`: the answer names the complaint's
  submission number.
- `REL-2026-000003` is only a context link (`references`) to the enforcement
  proceeding number.
- `REL-2026-000004` is **ambiguous**: the bank letter and the complaint share the
  proceeding number, but nothing proves the letter answers the complaint. It stays
  `candidate_review` and is not traversed as a response chain.

## Rows

| Relationship ID | Type | Source document | Target document | Chain ID | Link basis | Confidence | Review bucket | Evidence |
|---|---|---|---|---|---|---|---|---|
| `REL-2026-000001` | `challenges` | `[[document-snapshots/DOC-2026-000002]]` | `[[document-snapshots/DOC-2026-000001]]` | `CHAIN-2026-000001` | enforcement number 00001/26/99999-ИП | `confirmed` | `confirmed` | The complaint's subject is the order of 02.02.2026. |
| `REL-2026-000002` | `responds_to` | `[[document-snapshots/DOC-2026-000003]]` | `[[document-snapshots/DOC-2026-000002]]` | `CHAIN-2026-000001` | submission number DEMO-9000001 | `confirmed` | `confirmed` | The decision cites complaint DEMO-9000001 of 20.02.2026 and refuses it. |
| `REL-2026-000003` | `references` | `[[document-snapshots/DOC-2026-000004]]` | `00001/26/99999-ИП` | none | enforcement number | `confirmed` | `confirmed` | Context only: the bank letter names the proceeding. Not a procedural link. |
| `REL-2026-000004` | `responds_to` | `[[document-snapshots/DOC-2026-000004]]` | `[[document-snapshots/DOC-2026-000002]]` | none | shared enforcement number only | `low` | `candidate_review` | Same proceeding number, but the letter never mentions the complaint or its number. Causality unproven; do not treat as an answer. |
| `REL-2026-000005` | `filing_receipt_for` | `[[document-snapshots/DOC-2026-000007]]` | `[[document-snapshots/DOC-2026-000002]]` | `CHAIN-2026-000001` | submission number DEMO-9000001 | `confirmed` | `confirmed` | The portal receipt carries the same submission number and date. |
| `REL-2026-000006` | `challenges` | `[[document-snapshots/DOC-2026-000006]]` | `[[document-snapshots/DOC-2026-000003]]` | `CHAIN-2026-000002` | decision number 99999/26/000002 | `confirmed` | `confirmed` | The draft's subject is the refusal of 05.03.2026. The draft is not proven filed; the relation records what the text challenges. |
