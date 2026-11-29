# Demo vault (fictional)

A small, fully invented vault for trying the workflow. Every person, body,
number and document here is made up. The applicant is "Образцов Образец
Образцович", the bodies are fictional ("ОСП № 1 Вымышленного района …", "Вымышленный
банк"), and every number (such as `00001/26/99999-ИП` and submission number
`DEMO-9000001`) is a placeholder. Nothing here is legal advice or a real case.

Use it as a fixture: `export GTA_VAULT_ROOT=$PWD/examples/demo-vault`.

## The story in seven documents

| Doc | What it is | What it demonstrates |
|---|---|---|
| `DOC-2026-000001` | Order opening enforcement proceeding | Foundational document; the proceeding number is its own `registration_number`. |
| `DOC-2026-000002` | Complaint against the order | **One document, two file variants**: an editable `.docx` (`FILE-…02`, unsigned) and a PDF with a nominal signature mark (`FILE-…03`). |
| `DOC-2026-000003` | Decision refusing the complaint | A confirmed `responds_to`: the text cites the complaint's submission number. |
| `DOC-2026-000004` | Letter from a bank mentioning the same proceeding number | **Ambiguous relation**: shared number, no proven causality. `REL-…04` stays `candidate_review`; only the context link `REL-…03` is confirmed. |
| `DOC-2026-000005` | Scanned reply, OCR stops on page 1 of 3 | **Incomplete OCR**: `completeness: partial`, `needs_review: true`, fields left empty, row in the semantic audit index. |
| `DOC-2026-000006` | Draft challenge of the refusal | **Prepared but not confirmed**: no receipt, `current_status: draft`, deadline `filing_status: presumed`, chain `prepared_not_proven_sent`. |
| `DOC-2026-000007` | Portal receipt for the complaint | Independent evidence that turns the complaint's filing into `confirmed`. |

**Example policy.** This demo's `registry/deadline-policy.json` sets
`clock: document_date_as_filing` (the document date stands in for the filing date;
the filing is labelled `presumed`) only to show how a presumption is labelled. It is
an example of one owner's practice, not the default: `templates/vault/` ships
`clock: confirmed_filing_only`, where nothing is assumed (see
`docs/methodology.md`, section 8).

Control points (`registry/deadlines.jsonl`):

- `DL-2026-000001`: complaint, `filing_status: confirmed`, internal control date
  from the policy's fallback period (the external rule is not confirmed here).
- `DL-2026-000002`: the draft, `presumed`, shown as needing a human answer.
- `DL-2026-000003`: a **personal reminder** (`ручной_контроль`,
  `control_date_kind: internal_reminder`). It is not a statutory deadline.

## Files

The original files in `raw/sources/demo-case/` are generated demonstration files
(real PDFs and Word documents with invented text). The "OCR" for
`0005-scan-reply.pdf` is simulated by cutting the extraction short. The
`.docx` extraction records a fallback because MarkItDown failed on the Word files
in the environment where the demo was built; see the front matter of
`wiki/extracted-sources/`. Registry rows carry English working notes and Russian
legal terms, as in a real vault.
