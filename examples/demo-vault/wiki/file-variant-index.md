# File Variant Index

Demo vault. Physical variants of canonical documents. Each row binds a stored file
to an existing `DOC-*`; `signature_status` lives here, never on the document.
`DOC-2026-000002` has two variants (an editable Word file and a PDF with a nominal
signature mark; the demo has no real electronic signature).

## Table

| Variant ID | Document ID | Signature | Role | Format | Modified | SHA | Source path |
|---|---|---|---|---|---|---|---|
| `FILE-2026-000001` | `DOC-2026-000001` | `signed` | `signed_copy` | `pdf` | 2026-02-02 09:00:00 | `aa5fe690eb2f3b27` | `raw/sources/demo-case/0001-enforcement-order.pdf` |
| `FILE-2026-000002` | `DOC-2026-000002` | `unsigned` | `editable_word` | `docx` | 2026-02-20 09:30:00 | `76236386d20d7ec1` | `raw/sources/demo-case/0002-complaint.docx` |
| `FILE-2026-000003` | `DOC-2026-000002` | `signed` | `signed_copy` | `pdf` | 2026-02-20 10:05:00 | `e86430e50cef9754` | `raw/sources/demo-case/0002-complaint-signed.pdf` |
| `FILE-2026-000004` | `DOC-2026-000003` | `unknown` | `source_pdf` | `pdf` | 2026-03-05 15:00:00 | `e16a53137c7a8a5c` | `raw/sources/demo-case/0003-complaint-decision.pdf` |
| `FILE-2026-000005` | `DOC-2026-000004` | `unknown` | `source_pdf` | `pdf` | 2026-03-12 11:00:00 | `89c7573fbf27b232` | `raw/sources/demo-case/0004-bank-letter.pdf` |
| `FILE-2026-000006` | `DOC-2026-000005` | `unknown` | `scan_or_ocr` | `pdf` | 2026-03-18 12:00:00 | `e916c23f67b08185` | `raw/sources/demo-case/0005-scan-reply.pdf` |
| `FILE-2026-000007` | `DOC-2026-000006` | `unsigned` | `editable_word` | `docx` | 2026-03-25 18:00:00 | `a5549d1078d684b3` | `raw/sources/demo-case/0006-draft-complaint.docx` |
| `FILE-2026-000008` | `DOC-2026-000007` | `not_applicable` | `portal_receipt` | `txt` | 2026-02-20 10:16:00 | `8196912cd96e9430` | `raw/sources/demo-case/0007-submission-receipt.txt` |
