#!/usr/bin/env python3
"""Run a SQL file against the generated DuckDB database of a vault."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import vault_config


DEFAULT_DB = vault_config.derived_dir() / "local-data/duckdb/court_index.duckdb"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Run SQL against the local DuckDB database of a vault.")
    parser.add_argument("sql_file", type=Path, help="SQL file to execute.")
    parser.add_argument("--root", type=Path, default=None,
                        help="Vault root. Defaults to $GTA_VAULT_ROOT, then the current directory.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB,
                        help="DuckDB database path (relative to the vault root).")
    args = parser.parse_args(argv)

    try:
        import duckdb
    except ImportError as exc:
        raise SystemExit(
            "DuckDB Python package is not installed. Run with: "
            "uv run --with duckdb python tools/run_duckdb_sql.py <sql-file> --root <vault>"
        ) from exc

    root = vault_config.vault_root(args.root)
    db_path = args.db if args.db.is_absolute() else root / args.db
    sql = args.sql_file.read_text(encoding="utf-8")
    con = duckdb.connect(db_path.as_posix(), read_only=True)
    try:
        for statement in [part.strip() for part in sql.split(";") if part.strip()]:
            if statement.startswith("--"):
                statement_lines = [
                    line for line in statement.splitlines() if not line.lstrip().startswith("--")
                ]
                statement = "\n".join(statement_lines).strip()
            if not statement:
                continue
            print(con.sql(statement))
    finally:
        con.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
