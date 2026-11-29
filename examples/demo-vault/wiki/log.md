# Log

Append-only. Demo entries (fictional).

## [2026-02-20] ingest | Order and complaint with portal receipt

- Read `raw/sources/demo-case/0001-enforcement-order.pdf`, `0002-complaint-signed.pdf`,
  `0002-complaint.docx` and `0007-submission-receipt.txt`.
- Created [[document-snapshots/DOC-2026-000001]], [[document-snapshots/DOC-2026-000002]],
  [[document-snapshots/DOC-2026-000007]]; variants `FILE-2026-000001`-`000003`, `000008`;
  relations `REL-2026-000001`, `REL-2026-000005`; chain `CHAIN-2026-000001`.
- Word and PDF of the complaint are two variants of one document (same text), not two documents.
- Control point `DL-2026-000001` created in the same session: filing confirmed by the
  portal receipt, internal control date 2026-03-06 by the policy fallback. Calendar not
  changed (`pending`).

## [2026-03-06] ingest | Decision on the complaint

- Read `0003-complaint-decision.pdf`. Created [[document-snapshots/DOC-2026-000003]],
  `FILE-2026-000004`, `REL-2026-000002` (the text cites the complaint's number).
- Event `EVT-2026-000002` (`response_confirmed`) appended; the refusal is a
  substantive answer, the follow-up decision stays with the human.

## [2026-03-12] ingest | Bank letter that shares the proceeding number

- Read `0004-bank-letter.pdf`. Created [[document-snapshots/DOC-2026-000004]],
  `FILE-2026-000005`, context link `REL-2026-000003`.
- `REL-2026-000004` (`responds_to` the complaint) recorded as `candidate_review`: the letter
  never mentions the complaint; the shared proceeding number does not prove causality.
- Internal reminder `DL-2026-000003` created at the human's request. It is not a
  statutory deadline.

## [2026-03-18] ingest | Scanned reply, extraction incomplete

- Read `0005-scan-reply.pdf`; OCR output stops on page 1 of 3
  ([[extracted-sources/0005-scan-reply-pdf]]).
- Created [[document-snapshots/DOC-2026-000005]] as `draft`, `needs_review: true`; fields
  left empty instead of guessed; row added to [[semantic-audit-index]].

## [2026-03-25] ingest | Draft challenge of the refusal

- Read `0006-draft-complaint.docx`. Created [[document-snapshots/DOC-2026-000006]]
  (`current_status: draft`), `FILE-2026-000007`, `REL-2026-000006`, chain `CHAIN-2026-000002`
  (`prepared_not_proven_sent`).
- Control point `DL-2026-000002` created under the policy "document date = filing
  date": `filing_status: presumed`. No receipt exists; the filing is not confirmed.

## [2026-03-26] lint | Demo vault

- Checked: every `variant_ids` and `relationship_ids` entry resolves; all `DOC` ids in
  the variant index have snapshots; no `synced` calendar row lacks an event id.
- Open: `DOC-2026-000005` extraction incomplete; `REL-2026-000004` unproven;
  `DL-2026-000002` waits for the human's answer on whether the draft was filed.
