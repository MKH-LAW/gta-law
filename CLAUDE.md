# CLAUDE.md

The operating schema for this repository and for any vault managed with it is
[AGENTS.md](AGENTS.md). Read it in full before doing anything else; the rules
there apply to Claude Code exactly as written.

Quick orientation:

- Vault paths come from environment variables (`GTA_VAULT_ROOT`,
  `GTA_SOURCES_ROOT`, `GTA_DERIVED_DIR`, `GTA_RUNTIME_DIR`); see
  `docs/methodology.md`, section "Configuration".
- `templates/vault/` is the empty vault; `examples/demo-vault/` is a fictional
  vault for trying the workflow.
- Never write under `raw/`. Never present a presumed filing as confirmed. Never
  take an external action without explicit authorisation.
- Never commit real case data. Run `python3 scripts/privacy/scan_repo.py` before
  committing.
- Conventional commits: `feat|fix|docs|refactor|test|chore: description`.
