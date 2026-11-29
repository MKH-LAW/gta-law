# Procedural Chain Registry

Demo vault. Each row is a standalone chain with a subject. `DOC-2026-000003` is a
member of two chains: it answers the first complaint and is the anchor of the
second (the draft challenge).

## Table

| Chain ID | Subject | Type | Anchor | Number | Status | Documents | Next action | Review flags | Open questions |
|---|---|---|---|---|---|---|---|---|---|
| `CHAIN-2026-000001` | Жалоба на постановление о возбуждении ИП 00001/26/99999-ИП | `обжалование` | `DOC-2026-000001` | 00001/26/99999-ИП | `answered_denied` | DOC-2026-000001, DOC-2026-000002, DOC-2026-000003, DOC-2026-000007 | Human decides whether to challenge the refusal (see CHAIN-2026-000002). | none | none |
| `CHAIN-2026-000002` | Жалоба на постановление об отказе по жалобе (черновик) | `обжалование` | `DOC-2026-000003` | 99999/26/000002 | `prepared_not_proven_sent` | DOC-2026-000003, DOC-2026-000006 | Human decides whether to sign and file. Escalation ladder, if filed: next authority up is the territorial office (fictional). | `no_filing_evidence` | Was the draft filed? No receipt exists. |

## Records

### CHAIN-2026-000002 Update

```yaml
chain_id: CHAIN-2026-000002
chain_subject: "Жалоба на постановление об отказе по жалобе (черновик)"
chain_type: обжалование
anchor_document: DOC-2026-000003
anchor_number: 99999/26/000002
current_status: prepared_not_proven_sent
next_action: "Human decides whether to sign and file; no filing evidence exists."
review_flags:
  - no_filing_evidence
documents:
  - DOC-2026-000003
  - DOC-2026-000006
```
