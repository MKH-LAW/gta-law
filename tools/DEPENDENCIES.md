# Dependencies of the vault tools

The tools are written to run on the Python standard library alone. Everything
else is optional or only needed for development.

## Runtime

| Requirement | Version | Needed for |
|---|---|---|
| Python | 3.11 or newer (suite run on 3.11, 3.13 and 3.14) | all tools |
| `sqlite3` module with FTS5 | SQLite 3.38 or newer (FTS5 and JSON functions); tested with 3.53 | graph builder, local index, CLI, dashboard. The python.org, Homebrew and Debian/Ubuntu builds include FTS5. |
| `zoneinfo` time-zone data | system tz database, or the `tzdata` package on Windows | deadline calendar (`GTA_TIMEZONE`) |
| Git | any recent version | not used by these tools |

No third-party package is imported by the core tools. Install nothing to build
the graph, search it, run the CLI or serve the dashboard.

## Optional

| Package or binary | Version tested | Needed for | How to get it |
|---|---|---|---|
| `duckdb` (Python package) | 2.0.1 | DuckDB and Parquet export in `build_court_graph_registry.py` and `build_local_court_index.py`; `run_duckdb_sql.py` | `uv run --with duckdb python tools/<script>.py ...` (no install), or `pip install duckdb` |
| A system opener (`open`, `xdg-open`) | OS default | "open note" and "open source file" in the CLI and dashboard | part of macOS/most Linux desktops; override with `GTA_OPEN_COMMAND` |
| Obsidian | any current version | the `obsidian://` links; the vault itself is plain Markdown and works without it | https://obsidian.md |
| `uv` | 0.12 | running scripts with throw-away dependencies | https://docs.astral.sh/uv/ |

Without DuckDB, run the builders with `--no-duckdb --no-parquet`. The SQLite
files are complete on their own; DuckDB only adds a second, columnar copy for
analytical SQL.

## Development

| Package | Version tested | Needed for |
|---|---|---|
| `pytest` | 9.1 | `python3 -m pytest tests/tools -q` |
| `ruff` | 0.15 | `python3 -m ruff check tools tests/tools` |

## Declaring them in `pyproject.toml`

```toml
[project]
requires-python = ">=3.11"
dependencies = []                 # the tools use the standard library only

[project.optional-dependencies]
duckdb = ["duckdb>=2.0"]
dev = ["pytest>=8", "ruff>=0.5"]
```
