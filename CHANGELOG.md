# Changelog

**English** · Русский: не переведено

All notable changes. The format follows [Keep a Changelog](https://keepachangelog.com/);
versions are not yet published.

## [0.1.0] - unreleased

First de-identified port of a working legal-document pipeline. The repository is
private until the release checklist is complete; licence: MIT.

### Added

- Operating schema for agents (`AGENTS.md`, `CLAUDE.md`) and a methodology
  guide ([docs/methodology.md](docs/methodology.md)).
- Empty vault template (`templates/vault/`) and a fictional demo vault with seven
  documents (`examples/demo-vault/`).
- Vault tools: graph registry builder, deadline classification and calculation,
  append-only control-action journal, full-text index, command-line navigation,
  a local dashboard and a read-only SQL runner ([docs/tools.md](docs/tools.md)).
- Extraction and OCR package with a status model, a queue, source search and
  optional off-by-default Hindsight and TypeSafe integrations
  ([docs/extraction.md](docs/extraction.md)); `extraction.ocr_export` saves OCR text
  that a person has reviewed into the vault so the local search finds it.
- Five agent skills and their scenario notes ([docs/skills.md](docs/skills.md)).
- Playbooks for five channels, plus the status, approval and monitoring models
  ([docs/playbooks/](docs/playbooks/README.md)); eight Russian document templates
  and three working documents ([templates/documents/](templates/documents/README.md)).
- Privacy scanner for the tree and Git history (`scripts/privacy/scan_repo.py`).
- Entry-point documentation: README, quickstart, architecture, privacy,
  limitations, licence options, release checklist, security policy,
  contributing guide.
- Russian translation of the README, quickstart, architecture, privacy,
  limitations, methodology and playbooks (`README.ru.md`, `docs/ru/`).

### Final integration pass (2026-11-29)

- Privacy scanner: reads `.env*`, `*.example`, `.js`, `.css`, `.html`, `.yml/.yaml`,
  `.toml` and `.sh` as text; a PDF or Word file passes only through the reviewed
  list `scripts/privacy/reviewed-binaries.txt` (path and SHA-256, re-reported when
  the file changes); 25 tests in `tests/privacy/`; `scripts/check.sh` no longer
  filters the scanner output.
- Packaging: `dashboard` and `tools` are installed packages, so `python -m
  dashboard` works from the installed environment in any directory.
- Documentation: README, `README.ru.md` and the docs index link the install guide,
  dependencies, dashboard, optional services, `recipes/` and `scripts/install.sh`;
  language-switch lines on the methodology and all playbooks; dashboard variables
  and flags in `tools/CONFIG.md`; Python 3.11 floor stated everywhere; Hindsight
  URL must include `/v1/default/banks`; the submission interval is the profile
  parameter `fssp_submissions.min_interval_minutes`, not a fixed rule in
  `AGENTS.md`; Graphify listed as non-canonical in the limitations; `.gitignore`
  covers `graphify-out/`.
- Corrections: the methodology and limitations still described the old default
  filing clock and a calendar ending in 2026; the titles of КАС ст. 218 and of
  Закон № 59-ФЗ in the playbooks were wrong.
- Russian translation re-synced with the consistency pass (filing-clock policy,
  2027 calendar, status-to-field mapping, owner examples) and proofread; the
  release checklist records the state of each item.

### Known gaps

See [docs/limitations.md](docs/limitations.md). In short: no lawyer review,
norms verified only on secondary sources, portal steps are 2026 observations, no
measured accuracy for OCR or classification, no independent УКЭП verification,
calendar for 2023 to 2027 only.
