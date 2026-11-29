# Text extraction, OCR and source search

This is the stage between a pile of original files and a vault you can search.
It turns PDFs, Word files and scans into text, says honestly how good that text
is, keeps unreadable files out of the queue, and finds the exact passage of a
stored text for a question. It never changes an original and, by default, never
uses the network.

Machine-made text is a derivative, not evidence of what a document says.
Names, dates, numbers and amounts in OCR output must be checked against the
original page before you rely on them. A legal conclusion is yours to draw.

Settings: [../extraction/CONFIG.md](../extraction/CONFIG.md).
Packages, programs, versions and licences:
[../extraction/DEPENDENCIES.md](../extraction/DEPENDENCIES.md).
Design background: [extraction-adr-001.md](extraction-adr-001.md) (Proposed).

## Pipeline

```
originals (GTA_SOURCES_ROOT, read-only)
   │  inventory, hash, size bound, "changed while reading" check
   ▼
convert ── MarkItDown ─▶ Poppler pdftotext / LibreOffice / built-in readers
   │          each attempt is recorded; the result gets a status
   ├─ ok ───────────▶ wiki/extracted-sources/<id>-<hash>.md  (+ .json provenance)
   │                  and a queue record (review:required)
   ├─ needs_ocr ────▶ recovery list ─▶ OCR queue (Tesseract rus+eng, 300 dpi)
   │                                   accepted pages ─▶ queue record (ocr_unreviewed);
   │                                   not in the local search until reviewed and
   │                                   saved with ocr_export (see below)
   │                                   weak pages ─▶ needs_review (nothing invented)
   └─ partial / empty / converter_missing / unsupported / failed
                    ▶ held for a person; never queued as text
queue ─▶ segments (long records) ─▶ dedupe (strict) ─▶ curation holds
   │
   └─ optional, off by default: feed to Hindsight (--allow-network)
search: local text (default) or Hindsight (--hindsight --allow-network)
```

## Statuses

Every extraction ends in exactly one status.

| Status | Meaning | Text kept? | Counts as a successful read? |
|---|---|---|---|
| `ok` | At least 100 characters, no quality warning | yes | **yes** |
| `partial` | Some text, but short, garbled (many replacement characters) or of guessed encoding | not written to the vault | no, a person must look |
| `empty` | The converter ran and found nothing (non-PDF) | no | no |
| `needs_ocr` | PDF with no text layer, or an image | no | no, goes to OCR |
| `converter_missing` | A needed program is not installed | no | no |
| `unsupported` | No reader for this format, or an Office lock file | no | no |
| `failed` | The file or a converter raised an error | no | no |

Only `ok` is a successful read (`extraction.status.is_successful_read`).
Short, empty and text-less results are never queued, never described as read
and never replaced by invented text. Warnings such as `low_letter_ratio` are
shown but are not proof of legal completeness.

OCR text is accepted into the queue only if it has at least 100 characters
overall and, for each page with 20 or more characters, a mean word confidence
of at least 50. This is a technical gate, not validation: handwriting, dates
and identifiers can be wrong at any confidence. Accepted OCR records carry
`review:required` and `classification: ocr_unreviewed`.

Queue record states: `queued`, `prepared`, `submitted`, `completed`,
`retry_wait`, `needs_review`, `review_hold`, `segmented`, `alias_wait`,
`alias_completed`. `segmented` and `alias_*` are bookkeeping, not completion.
`ocr_mapped` on a file means "queued", not "imported".

## Tools

| Tool | Role |
|---|---|
| MarkItDown | First choice for PDF, Word, Excel and text. Run in a subprocess, local paths only, no LLM and no cloud endpoint. Optional. If it crashes on a Word file (reported for 0.1.9) the built-in `.docx` reader takes over and the record carries the warning `markitdown_error_fallback_used`; see `extraction/DEPENDENCIES.md`. |
| Poppler `pdftotext -layout` | PDF text layer when MarkItDown gives too little. `pdftoppm` renders pages and `pdfinfo` counts them for OCR. |
| Tesseract, `rus+eng` | OCR of text-less PDFs and photos. One page at a time at 300 dpi; every page is cached so a restart redoes nothing. |
| LibreOffice (headless) | `.doc` and `.odt` fallback. Optional. |
| Built-in readers | `.txt` (UTF-8, else guessed cp1251, flagged) and `.docx` text (no DTD or entities, size-limited). Header, footer and embedded images are not read and are flagged. |

## Commands

Set `GTA_VAULT_ROOT` and `GTA_SOURCES_ROOT` first (see CONFIG.md), then run
from the repository root.

```bash
# 1. Scan the sources, extract new or changed files, queue the successful reads
python3 -m extraction.source_sync sync

# 2. Re-extract short vault stubs from their originals (writes the OCR recovery list)
python3 -m extraction.recover_short

# 3. OCR everything on the recovery lists (restartable)
python3 -m extraction.ocr_queue

# 3b. Try other page-segmentation modes on weak pages (does not change state)
python3 -m extraction.ocr_retry_layout

# 4. Map the vault's Markdown (wiki/ and raw/) into the local queue
python3 -m extraction.full_queue prepare

# 3c. After you have compared the OCR text with the page images: save it into the
#     vault so the local search finds it (see the note below)
python3 -m extraction.ocr_export --list
python3 -m extraction.ocr_export <sha256-prefix> --reviewed-by "A. B." --note "dates re-read"

# 5. Ask a question; the answer is exact quotes with line numbers
python3 -m extraction.source_search "hearing date in case 2а-123/2030"
```

**What the local search can and cannot find.** `source_search` (without
`--hindsight`) reads only `wiki/extracted-sources/` and the registry cards in
`wiki/document-snapshots/`. Text from a text layer (`ok` in step 1) is searchable
there. Text from **OCR stays in the queue database and in
`<work>/ocr/<hash>/page-N.txt`**, so the local search does not find it until a
person has read the page images against the OCR text and runs step 3c.
`ocr_export` writes the text to `wiki/extracted-sources/` with a sidecar that
records `reviewed_by`, the time and your note. It refuses to run without
`--reviewed-by`, without an accepted OCR result, or if the derivative already
exists, and it never touches the original or the queue. The reviewer's name is an
attestation the tool cannot check; the text stays a machine reading. The other
route is Hindsight (`--hindsight --allow-network`, see below).

`extraction.recover_portal_ocr` re-OCRs a bounded set of portal downloads
(decisions delivered as scans) from a manifest of folder, name, SHA-256 and
size. It writes a versioned derivative, a provenance file, visual-review page
renders and a report, refuses to overwrite any of them, and only queues with
`--enqueue`. `--normalize` needs ImageMagick.

## Safety rules the code enforces

- Originals are only read. Paths must stay inside the sources root; absolute
  paths, `..` and symlinks are refused; files over 100 MB are refused; a file
  that changes while being read is rejected; a recorded SHA-256 must match.
- Derived text is never written over an existing derivative.
- Queue payloads are not altered by holds, segmentation or dedupe; they only
  change status.
- Dedupe merges only records with identical text and identical non-provenance
  scope (document, tags, number roles, metadata). Distinct number roles or
  documents are never merged.
- Curation holds: if `curation-policy.json` in the working area lists audited
  relations, documents or records, matching queued records become
  `review_hold` and are never sent. NUL bytes and Office owner files are held
  automatically. A held record must not be retried automatically.
- Source search returns slices of stored text with offsets; a number found in
  a source does not prove who owns it or which case it belongs to; "nothing
  found" does not mean "does not exist". Registry cards and extracted text are
  labelled differently and are not independent proof of each other.

`curation-policy.json` format:

```json
{"version": 1,
 "relations": {"REL-2030-000001": {"status": "rejected"}},
 "blocked_documents": ["DOC-2030-000002"],
 "blocked_records": ["DOC-2030-000003:source:abc"],
 "blocked_reference_pairs": [["DOC-A", "DOC-B"]]}
```

## Optional services (off by default)

**Hindsight** is a retrieval projection of the queue. It is not canonical and
it is not needed to extract, OCR or search locally. A local stack with
permissive default models is in [`recipes/hindsight`](../recipes/hindsight/README.md).
`full_queue feed` and `source_search --hindsight` refuse to run without
`--allow-network` and a configured `GTA_HINDSIGHT_URL`. The URL must include the
API prefix, for example `http://127.0.0.1:8888/v1/default/banks` (the client
appends `/<bank>/memories`); the feeder keeps at most 64 records in flight,
sends batches of 8 with deterministic operation IDs (a lost reply is retried
with the same ID), retries failures after 10 minutes and quota errors after 2
hours, and parks a batch as `needs_review` after three retries. Check which LLM
provider your server uses before feeding: document text goes to it. The original
deployment had a guard that refused to feed when the server was not on an
approved provider route; that guard depended on its container set-up and is not
included. `feed` accepts a `provider_check` callable for your own guard.

**TypeSafe classifier** (`extraction.typesafe_document_classifier`) suggests a
document kind (order, ruling, complaint, claim, motion, application, notice,
receipt, evidence or unclassified) for one extracted text. It sends the text to
a hosted API and runs only with `--allow-external-document-text` and
`TYPESAFE_API_KEY`. Its accuracy has not been measured on any labelled sample;
the 0.85 and 0.90 thresholds are untested defaults. It never edits a record, a
tag or `review:required`; its best outcome is `candidate_for_human_review`.

## What was not carried over, and why

- One-off pilot and migration scripts for a single batch of portal downloads
  (resume, rename, ingest, pilot consolidation, concurrency trial).
- Scripts that ran over SSH against a second machine as a byte source:
  replaced by reading a local sources root.
- The live acceptance suite that asked twenty questions of one real corpus.
  Its expected answers were case data; the verbatim-quote property it checked
  is covered by the unit tests.
- The job that wrote normalised dates and identifiers into a Hindsight
  PostgreSQL schema; it depends on that database and its migrations.

## Limits

- No check of meaning: a clean `ok` read can still be the wrong document.
- Search is keyword and identifier based, not semantic.
- Only POSIX systems (file locks use `fcntl`).
- Linux and macOS paths for external programs are looked up on `PATH`; on
  other systems set the `GTA_*` program variables.
