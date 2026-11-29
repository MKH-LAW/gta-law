# Extraction configuration

All locations and external programs come from environment variables or
command-line flags. Nothing is hard-coded: no home directory, host name,
credential or case identifier appears in the code. Flags override variables.

The variable names `GTA_VAULT_ROOT` and `GTA_SOURCES_ROOT` are shared with the
rest of the repository (vault tooling, templates).

## Locations

| Variable | Flag | Default | Meaning |
|---|---|---|---|
| `GTA_VAULT_ROOT` | `--vault` | none (required) | Vault root. Derived text is written to `wiki/extracted-sources/`; `wiki/` and `raw/` Markdown is read by the queue. |
| `GTA_SOURCES_ROOT` | `--sources` | none | Directory holding the original files (PDF, Word, text, scans). Read-only for every tool here. |
| `GTA_EXTRACTION_WORK` | `--work` | `<vault>/.gta-runtime/extraction` | Private working area: queue database, OCR cache, recovery lists, reports. |
| `GTA_SOURCES_LOGICAL_PREFIX` | none | `raw/sources` | Prefix of the stable logical path recorded for each source (`raw/sources/<path under GTA_SOURCES_ROOT>`). Logical paths, not machine paths, are what the vault stores. |
| `GTA_COLLECTION_TAG` | none | `gta-law` | Value of the `collection:` tag on queue records. |

The working area holds copies of originals, OCR page images and queue
databases. Keep it outside any Git repository (the default is inside the
vault, which is also private). Never commit it.

## External programs

Looked up on `PATH` unless a variable gives the full path. A missing program
yields the status `converter_missing`; it is never silently skipped.

| Variable | Program | Used for |
|---|---|---|
| `GTA_PDFTOTEXT` | Poppler `pdftotext` | PDF text layer |
| `GTA_PDFTOPPM` | Poppler `pdftoppm` | Render a PDF page to an image for OCR |
| `GTA_PDFINFO` | Poppler `pdfinfo` | PDF page count |
| `GTA_TESSERACT` | `tesseract` | OCR |
| `GTA_LIBREOFFICE` | `libreoffice` or `soffice` | `.doc` and `.odt` fallback |
| `GTA_MAGICK` | ImageMagick `magick` | Only with `--normalize` in portal OCR recovery |
| `GTA_MARKITDOWN_PYTHON` | Python interpreter that has MarkItDown | Default: the running interpreter. Set to `off` to disable MarkItDown (built-in readers and fallbacks only). |

## OCR

| Variable | Default | Meaning |
|---|---|---|
| `GTA_OCR_LANGUAGES` | `rus+eng` | Tesseract languages. The run stops with `converter_missing` if a language model is not installed. |
| `GTA_TESSDATA_DIR` | Tesseract's own | Directory with `*.traineddata`. When it contains `rus.traineddata` its SHA-256 is recorded in `ocr/engine.json`. |

## Optional network services (all off by default)

Nothing below is contacted unless you pass the named flag. Text sent to either
service leaves the machine.

| Variable | Used by | Meaning |
|---|---|---|
| `GTA_HINDSIGHT_URL` | `full_queue feed`, `source_search --hindsight` | Base URL of a Hindsight server you operate (`http` or `https` only), **including the API prefix**, e.g. `http://127.0.0.1:8888/v1/default/banks`: the client appends `/<bank>/memories`. No default. A local stack: [`recipes/hindsight`](../recipes/hindsight/README.md). |
| `GTA_HINDSIGHT_BANK` | same | Bank name in the URL path. Default `gta-law`. |
| `GTA_HINDSIGHT_API_KEY` | same | Bearer token. Read from the environment only; never printed or stored. |
| `TYPESAFE_API_KEY` | `typesafe_document_classifier` | TypeSafe key. Read from the environment only. |

Required flags: `--allow-network` (Hindsight) and
`--allow-external-document-text` (TypeSafe). Hindsight is a non-canonical
retrieval projection; the vault stays authoritative. The classifier result is
advisory, has no measured accuracy and always needs human review.

## Working-area layout

```
<work>/
  full-queue.sqlite        queue: files, records, operations, retry_state, aliases, holds
  full-inventory.json      counts from the last `full_queue prepare`
  curation-policy.json     optional, written by a person (see docs/extraction.md)
  priority-records.json    optional list of record IDs to send first
  recovery/*.json          sources that need OCR (written by source_sync, recover_short)
  ocr/<sha256>/            private copy, page images, page-N.json, pages.json
  ocr/state.json           per-source OCR state
  source-sync-reports/     one JSON report per run
  source-search/           saved search reports
```

## Commands

Run from the repository root with the variables above set.

```bash
python3 -m extraction.source_sync sync
python3 -m extraction.recover_short
python3 -m extraction.ocr_queue
python3 -m extraction.full_queue prepare
python3 -m extraction.source_search "your question or case number"
```

Optional, with network access:

```bash
python3 -m extraction.full_queue feed --allow-network
python3 -m extraction.source_search "question" --hindsight --allow-network
```
