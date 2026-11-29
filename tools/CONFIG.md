# Configuration of the vault tools

All tools resolve their locations through one module, [`vault_config.py`](vault_config.py).
Nothing is hard-coded to a machine, a user or a host. Every value has a default
that is relative to the **vault root**; environment variables override it.

The variables are read when a tool starts. Set them in your shell (or in the
environment of the agent that runs the tools) before you call a script.

## Where the vault is

| Variable | Default | Meaning |
|---|---|---|
| `GTA_VAULT_ROOT` | nearest ancestor of the current directory that contains `wiki/index.md`, else the current directory | Root of the vault: the folder that holds `wiki/`, `registry/` and `raw/`. Every tool also accepts `--root <dir>`, which wins over the variable. |
| `GTA_SOURCES_ROOT` | `<vault>/raw/sources` | Read-only folder with the original files. The logical prefix `raw/sources/` in snapshots resolves to it when `raw/sources` is not a symlink. Other `raw/...` paths and all `wiki/...` paths stay in the vault. A symlink `raw/sources -> /somewhere` works as well and needs no variable. |
| `GTA_RUNTIME_DIR` | `<vault>/.gta-runtime` | Generated inventory, locks and caches. Not legal canon; safe to delete. |
| `GTA_SOURCE_INVENTORY` | `$GTA_RUNTIME_DIR/source-inventory.json` | Optional JSON file `{"files": [{"path": "raw/sources/..."}]}` listing originals that exist on another machine. Registered paths found there are kept as they are instead of being "repaired" to a Markdown copy. Ignored when the file is absent. |

Snapshots keep writing `raw/sources/...` in the Markdown. The variable changes only
where a tool looks for the file, so a vault stays portable between computers.

## Where the registries are

All paths are relative to the vault root unless they are absolute.

| Variable | Default |
|---|---|
| `GTA_RELATION_INDEX` | `wiki/document-relationship-index.md` |
| `GTA_CHAIN_REGISTRY` | `wiki/procedural-chain-registry.md` |
| `GTA_FILE_LOOKUP_INDEX` | `wiki/file-lookup-index.md` |
| `GTA_FILE_VARIANT_INDEX` | `wiki/file-variant-index.md` |
| `GTA_DEADLINES` | `registry/deadlines.jsonl` |
| `GTA_CONTROL_ACTIONS` | `registry/control-actions.jsonl` |
| `GTA_DEADLINE_POLICY` | `registry/deadline-policy.json` |
| `GTA_AUTHORITY_ALIASES` | `registry/authority-aliases.json` |
| `GTA_DERIVED_DIR` | `derived` (a relative value is under the vault; an absolute one is used as is) |

Snapshots are always read from `wiki/document-snapshots/DOC-*.md`.
Derived data (SQLite, DuckDB, Parquet, manifests) is written under
`$GTA_DERIVED_DIR/local-data/` and `$GTA_DERIVED_DIR/court-graph/`. It is
disposable: delete it and rebuild.

## Behaviour

| Variable | Default | Meaning |
|---|---|---|
| `GTA_TIMEZONE` | `Europe/Moscow` | IANA time zone that defines "today" for deadline control. The statutory calendar built into `court_deadline_rules.py` is the Russian federal one regardless of this setting. |
| `GTA_OBSIDIAN_VAULT_NAME` | name of the vault folder | Vault name registered in Obsidian. It is used for `obsidian://open?vault=...` links. |
| `GTA_OPEN_COMMAND` | `open` (macOS), `xdg-open` (Linux), `os.startfile` (Windows) | Command used to open a file or note from the CLI and the dashboard. The target is appended as the last argument. |
| `GTA_DASHBOARD_HOST` | `127.0.0.1` | Interface the dashboard binds to. Keep it on loopback: the dashboard can write to the control-action journal and has no authentication. |
| `GTA_DASHBOARD_PORT` | `8765` | Preferred port. If it is busy, the dashboard picks a free one and prints it. |
| `GTA_EVIDENCE_SEARCH_COMMAND` | unset | Optional command of the dashboard's evidence-search adapter, split like a shell command line. Unset: the «Поиск доказательств» section stays hidden. See [`docs/dashboard.md`](../docs/dashboard.md#evidence-search-optional). |

### Dashboard flags and state

`python3 -m dashboard` (the dashboard package, see [`docs/dashboard.md`](../docs/dashboard.md)) reads every variable above. Its own flags:

| Flag | Meaning |
|---|---|
| `--root DIR` | Vault root; wins over `GTA_VAULT_ROOT`. |
| `--host`, `--port` | Override `GTA_DASHBOARD_HOST` and `GTA_DASHBOARD_PORT`. A host other than loopback is refused unless `--allow-non-loopback` is given; the dashboard has no login. |
| `--no-confirm` | Read-only mode: proposals can be saved, but nothing is confirmed into `registry/control-actions.jsonl`. |
| `--refresh-interval SECONDS` | Rebuild the graph in the background at this interval (default: never; the ↻ button does it on demand). |
| `--audit` | Build the file-completeness audit and the catalogue of originals, print a summary and exit. |

Its state (proposals, journal backups, audit results, status, lock) is kept in
`$GTA_RUNTIME_DIR/dashboard/` (default `<vault>/.gta-runtime/dashboard/`). It is
disposable, like everything under `GTA_RUNTIME_DIR`.

## Files that carry owner-specific policy

These live in the vault, not in the tools. A new vault starts without them and
gets neutral behaviour.

### `registry/deadline-policy.json`

Switches the generated deadline controls on and holds the rules that are a
choice of the vault owner. Without the file, deadlines are read as recorded and
nothing is calculated.

```json
{
  "enabled": true,
  "clock": "confirmed_filing_only",
  "verified_on": "2026-11-29",
  "review_by": "2026-12-31",
  "source_date_review_from_year": 2023,
  "historical_review_before_year": 2026,
  "fallback_internal_control": {"days": 14, "unit": "calendar", "basis": "internal policy"}
}
```

| Key | Effect |
|---|---|
| `enabled` | `true` turns on automatic controls and the assessment of each deadline. |
| `clock` | `confirmed_filing_only` (default for a new vault): no filing is assumed; the internal clock starts only from a deadline record with `filing_status: confirmed` and a `filing_date`, or from `filing_date_override`. `document_date_as_filing` (opt-in house policy): the document date starts the clock and the filing is labelled `presumed`. Under both, registration and forwarding do not postpone it. Any other value is rejected. |
| `verified_on`, `review_by` | Dates of the last check of the legal rules. After `review_by` a statutory date is downgraded to an estimate and the dashboard asks for a re-check. |
| `source_date_review_from_year` | Documents dated before this year need their date confirmed against the document itself (default 2023). |
| `historical_review_before_year` | Documents dated before this year get a note that the norm in force then must be checked (default 2026). |
| `fallback_internal_control` | Internal control period used when no external legal deadline is confirmed. `unit` is `calendar` or `working`. Without it, the statutory period of the matching rule is used as an estimate. |

### `registry/authority-aliases.json`

Maps the many spellings of an authority or of the vault owner to one canonical
label, so that filters in the dashboard group them. Matching is on casefolded
text with `ё` folded to `е`, and rules are tried in file order.

```json
{
  "owner": {"name": "Full Name", "labels": ["private person"]},
  "rules": [
    {"canonical": "Example District Court", "all": ["example", "district"], "any": ["court", "суд"]},
    {"canonical": "Example Prosecutor", "exact": ["example prosecutor"]}
  ]
}
```

`exact` matches the whole text; `all` needs every fragment; `any` needs at
least one. One built-in rule maps the Federal Bailiff Service to
`ФССП России`; everything else is yours.

## Not configurable by design

* The Russian federal production calendar for 2023-2027 and the deadline
  rules (`RULES`, `SOURCES` in `court_deadline_rules.py`) are law, not
  preference. Extend `CALENDAR_TRANSFERS` when a new year is published. A year
  that is missing is reported as "calendar not verified" and no date is
  invented.
* Controlled vocabularies (document kinds, outcomes, states) belong to the
  methodology, not to the tools.
