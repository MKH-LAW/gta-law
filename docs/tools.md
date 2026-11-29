# Vault tools

Small, local, standard-library Python programs that read a vault, build
disposable indexes from it, calculate control dates, keep an append-only journal
of control decisions and show the result in a terminal or a browser. They
carry out the checks the methodology asks for, so that an agent (or you) does
not have to hold hundreds of documents in memory.

Nothing here sends data anywhere. The dashboard listens on loopback only.

> The deadline logic is a working aid, not legal advice. It fails closed:
> when a rule, a date or its evidence is missing, the tool says so instead of
> inventing a date. Check every date that matters against the source document
> and the current text of the law.

## How the tools fit the method

The vault is Markdown. The wiki is **canonical**: snapshots, the relationship
index, the chain registry and the file registries are what you edit and review.
Everything the tools produce under `derived/` is **disposable** and can be
deleted and rebuilt at any time. Two registries are **append-only** and are the
only things besides the wiki that the tools write:
`registry/deadlines.jsonl` (planned controls) and
`registry/control-actions.jsonl` (decisions made on those controls).

```
raw/ originals ──► wiki/document-snapshots/DOC-*.md   (one card per document)
                   wiki/document-relationship-index.md (directed REL-… rows)
                   wiki/procedural-chain-registry.md   (CHAIN-… chains)
                   wiki/file-lookup-index.md (optional), file-variant-index.md (FILE-… ↔ DOC-…)
                   registry/deadlines.jsonl, control-actions.jsonl, deadline-policy.json
                              │
                              ▼  build_court_graph_registry.py
                   derived/court-graph/sqlite|duckdb|parquet   (graph, deadlines, actions)
                   derived/local-data/…                         (full-text index)
                              │
                              ▼
        obsidian_court_cli.py   run_court_dashboard.py   run_duckdb_sql.py
```

Configuration (vault location, registry names, time zone) is described in
[`tools/CONFIG.md`](../tools/CONFIG.md). Dependencies are in
[`tools/DEPENDENCIES.md`](../tools/DEPENDENCIES.md).

All commands below are run from the repository root and take the vault with
`--root <vault>` or `GTA_VAULT_ROOT`:

```bash
export GTA_VAULT_ROOT=/path/to/your/vault
```

## Tools

### `build_local_court_index.py`: full-text index of the snapshots

Reads every `wiki/document-snapshots/DOC-*.md`, parses the front matter, the
title, the summary and the variant table, and writes a SQLite database with an
FTS5 search table. Optionally also DuckDB and Parquet copies.

| | |
|---|---|
| Input | snapshots under `wiki/document-snapshots/` |
| Output | `derived/local-data/sqlite/court_index.sqlite`, `duckdb/court_index.duckdb`, `parquet/*.parquet`, `manifest/latest.json` |
| Tables | `documents`, `file_variants`, `document_chains`, `document_relationships`, `source_paths`, `meta`, `documents_fts` |

```bash
python3 tools/build_local_court_index.py --no-duckdb --no-parquet
python3 tools/build_local_court_index.py --no-build --query "жалоба срок" --match-mode all
```

`--match-mode` is `any` (OR of prefix terms, default), `all` (AND) or `raw`
(SQLite FTS syntax). The build writes to a temporary file and replaces the
database only on success, so a failed run never leaves a half-built index.

### `build_court_graph_registry.py`: the typed procedural graph

Compiles the wiki registries into one SQLite graph. This is the database the
CLI and the dashboard read.

| | |
|---|---|
| Input | snapshots; relationship index (`REL-…` rows: type, source, target, chain, anchor, confidence, status); chain registry (`CHAIN-…`); file lookup and file-variant indexes (`FILE-…` bound to `DOC-…`); `registry/deadlines.jsonl`; `registry/control-actions.jsonl`; `registry/deadline-policy.json` |
| Output | `derived/court-graph/sqlite/court_graph.sqlite`, optional `duckdb/court_graph.duckdb` and `parquet/`, `manifest/latest.json` |
| Tables | `graph_nodes`, `documents`, `file_variants`, `chains`, `chain_members`, `relations`, `relation_evidence`, `deadlines`, `deadline_assessments`, `control_actions`, `control_action_events`, `document_fts`, `meta` |

```bash
python3 tools/build_court_graph_registry.py --no-duckdb --no-parquet
uv run --with duckdb python tools/build_court_graph_registry.py   # with DuckDB + Parquet
```

What it checks while building, and refuses to continue on:

* a `REL-` id defined twice with different content;
* a control-action event that names an unknown document, deadline or chain;
* an invalid `filing_status` or a duplicate `deadline_id`;
* a missing `supporting_document_id` on an event that closes a control.

What it reports instead of guessing (counts in `meta` and the manifest):
snapshot relation ids missing from the index, index relations that no snapshot
references, file-registry rows without a document, conflicting file rows.
A file registry row binds a stored file to a document that must already exist;
it never creates a document or proves identity by itself. Source paths that no
longer exist are repaired only when a single file of that name (or the best
match by path tokens) exists under `raw/` or `uploads/`.

### `court_deadline_rules.py`: deadline classification and calculation

A library used by the graph builder; it has no command line. It is
deterministic: no network, no guesses from file names, no writes.

* `classify` picks one rule per document. Structured fields
  (`deadline_rule`, `court_procedure`, `deadline_stage`, `deadline_type`,
  `semantic_role`) outrank keyword heuristics, which are labelled
  `suggested`. Criminal-procedure, disciplinary and similar special
  procedures are never given the generic public-appeal deadline: they go to
  manual review.
* `assess` calculates the control date and explains it: the formula, the
  legal basis and source URLs, the evidence the dates rest on, and every
  reason the result is not yet trustworthy (`issues`). A date counts as
  **statutory** only when the rule is reviewed, exceptions were checked and
  the legal trigger date is backed by a document in the vault. Otherwise it is an **internal control** date
  (from `fallback_internal_control` in the policy) or **undetermined**.
* `compile_controls` also generates `DL-AUTO-DOC-…` controls for outgoing
  documents that have none, replays the journal's candidate-response
  decisions, and never lets an incoming answer's date replace the date of the
  outgoing filing.
* `runtime` turns an assessment into today's state: `due_today`, `due_soon`,
  `control_overdue`, `waiting`, `resolved`, `superseded`, `suspended`,
  `response_review`, `needs_review`.
* The built-in calendar is the Russian federal five-day calendar for
  2023-2027 including transferred days (2027: Government decree No. 1187 of
  17.09.2026). A year outside it is never treated as all working days: the
  calculation raises `CalendarYearError`, the assessment carries the visible
  "calendar not verified" issue and has no due date. Plain calendar-day periods do
  not use the calendar.
* The filing clock comes from `registry/deadline-policy.json`: `confirmed_filing_only`
  (default in the template vault) starts the internal clock only from a confirmed
  filing or `filing_date_override`; `document_date_as_filing` (opt-in, used by the
  demo vault as an example) uses the document date and marks the filing `presumed`.

The rules (`RULES`) cover: complaint, motion and suspension/termination
requests in enforcement proceedings (Federal Law 229-FZ), appeals under
Federal Law 59-FZ, appeals to the prosecutor's office (Instruction 45),
acceptance of a claim (Civil Procedure Code, Administrative Procedure Code),
court-fixed dates, and manual-review placeholders. Each carries its basis and
source link. Re-check them against the current text before relying on them;
`review_by` in the policy makes the tools remind you.

### `court_control_actions.py`: the control-action journal

Helpers for `registry/control-actions.jsonl`, an **append-only** log of what
was decided about each control. The current state of an action is the fold of
its events in `(recorded_at, event_id)` order.

| Event | Effect |
|---|---|
| `created`, `updated` | set fields, state, due date |
| `candidate_linked` | a document may be the answer: state `candidate_response_review` |
| `candidate_rejected` | back to `awaiting_response`; the history stays |
| `response_confirmed` | needs `supporting_document_id`; state `needs_decision` |
| `completed` | needs `supporting_document_id`; state `completed` |
| `reopened` | clears the evidence from the current projection; the journal keeps it |
| `deadline_overridden` | sets the due date and its source, like `updated`; the earlier value stays in the journal |

A control cannot be closed without naming the document that proves it. The
dashboard appends events through `write_staged_append`: the new journal is
written to a pending file, the database is rebuilt from it, and only then are
both replaced, so a failed rebuild leaves the canonical journal untouched.

### `obsidian_court_cli.py`: terminal navigation

```bash
python3 tools/obsidian_court_cli.py search "жалоба"              # full-text search, top 10
python3 tools/obsidian_court_cli.py doc DOC-2026-000001          # card, relations in and out, deadlines
python3 tools/obsidian_court_cli.py chain CHAIN-2026-000001      # members, relations, deadlines
python3 tools/obsidian_court_cli.py deadlines --bucket overdue   # all | overdue | due_soon | review
python3 tools/obsidian_court_cli.py open DOC-2026-000001 --print-only   # obsidian:// link
python3 tools/obsidian_court_cli.py rebuild --sqlite-only        # rebuild the graph
```

It reads `derived/court-graph/sqlite/court_graph.sqlite`; run the graph
builder first (or `rebuild`).

### `run_court_dashboard.py` + `court_dashboard_data.py`: local dashboard

A single-page browser dashboard served with the standard library
(`http://127.0.0.1:8765/`, no external assets, no network access). The
interface text is in Russian.

* **Work queue** in six categories: overdue control, a specific action is
  needed, verify a candidate answer, waiting for an answer, data missing,
  completed.
* **Documents**, **chains** (timeline view), **deadlines** with filters, and
  open items such as outgoing documents without a direct response.
* **Decisions**: confirm or reject a candidate answer, complete a control,
  each requiring the supporting document. Decisions are appended to the
  journal as described above.
* **Open source file / open note**: opens the original or the Obsidian card
  with the system opener.

```bash
python3 tools/run_court_dashboard.py            # prints the URL
python3 tools/run_court_dashboard.py --port 9000
```

`court_dashboard_data.py` builds the JSON payload (`/api/dashboard.json`) and
is shared with the CLI. It never writes. It normalises authority names using
`registry/authority-aliases.json` so that filters group variants of one body.
The dashboard has no authentication; do not expose it beyond loopback.

### `run_duckdb_sql.py`: ad-hoc SQL

Runs a `;`-separated SQL file read-only against the DuckDB copy.

```bash
uv run --with duckdb python tools/run_duckdb_sql.py queries/overdue.sql --db derived/court-graph/duckdb/court_graph.duckdb
```

The default database is the local index copy
(`derived/local-data/duckdb/court_index.duckdb`).

### `vault_config.py`

Not a command. The single place where paths, the time zone and the system
opener are resolved; see `tools/CONFIG.md`.

## Typical sequence

1. Add or update snapshots, registries and the journals in the vault (the
   agent skills and the methodology describe how).
2. `python3 tools/build_court_graph_registry.py --no-duckdb --no-parquet`:
   fix anything it refuses.
3. `python3 tools/obsidian_court_cli.py deadlines --bucket review` or open the
   dashboard; confirm or reject candidate answers, complete controls with
   evidence.
4. Rebuild whenever the wiki changes. The derived layer is cheap to recreate.

## Tests

```bash
scripts/check.sh --no-history     # whole suite, lint and privacy scan (use ./.venv when it exists)
python3 -m pytest tests/tools -q  # only the tool tests
```

The tests use only invented documents (ids in the `DOC-2026-9xxxxx` and
`DOC-2026-0000xx` range, "Тестовая цепочка", fictional courts). They build
small vaults in a temporary directory and never touch a real one.

## What is not included

* `check_project_docs.py` and `install_documentation_hooks.py` (a git hook that
  enforces a change-record and changelog policy for the maintainer's own
  vault repository) are not part of this port. They enforce one team's
  repository policy and hard-code its file names, so they are not general
  tools.
* Extraction and OCR live in `extraction/`; document skills in `skills/`.
