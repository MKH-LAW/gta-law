# File Variant Index

Physical variants of canonical documents. A row binds a stored file to a `DOC-*`
that must already exist; it never creates a document. Rows without a valid
`DOC-*` stay a review queue and are reported as a coverage gap.

Columns are matched by name, so later dated sections may use slightly different
headers (`Variant ID` or `File ID`; `Document ID`; `Signature` or `Signature
status`; `Format`; `Source path`). `signature_status` lives here, never on the
document. Add new sections with a dated heading; do not rewrite old rows. Mark a
wrong ownership row as rejected in a line above it and add the correcting row.

## Table

| Variant ID | Document ID | Signature | Role | Format | Modified | SHA | Source path |
|---|---|---|---|---|---|---|---|
<!-- | `FILE-2026-000001` | `DOC-2026-000001` | `signed` | `signed_copy` | pdf | 2026-01-15 10:00:00 | `0123456789abcdef` | `raw/sources/example/decision.pdf` | -->
