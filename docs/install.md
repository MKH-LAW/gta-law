# Install

**English** · [Русский](ru/install.md)

This page takes you from nothing to a working copy with the demo vault, and
then to your own vault. You do not need to be a developer, but you will paste a
few commands into a terminal. Where a step changes something outside this
folder, it says so.

> The tools are working aids for a person who decides, signs and files. They are
> not legal advice. Nothing here sends your documents anywhere: the only network
> use is `pip` downloading packages during install.

## 1. What you need first

| You need | Check with | If missing |
|---|---|---|
| A terminal | macOS: Terminal app. Linux: any terminal. | |
| Git | `git --version` | macOS: `xcode-select --install` or `brew install git`. Debian/Ubuntu: `sudo apt install git` |
| Python 3.11 or newer | `python3 --version` | macOS: `brew install python`. Debian/Ubuntu: `sudo apt install python3 python3-venv` |

Windows is not supported natively (the extraction part needs a POSIX system).
Use WSL with Ubuntu.

You do **not** need the PDF and OCR programs to start. Add them in step 4 when
you want to read your own PDFs and scans.

## 2. Get the code and run the installer

```bash
git clone https://github.com/MKH-LAW/gta-law.git gta-law
cd gta-law
scripts/install.sh
```

(The repository is private until the owner publishes it; until then you need
access to it, or a copy of the folder from the owner.) The commands below call
this folder `gta-law`. If you put it elsewhere, use that path instead of
`~/gta-law` in step 6.

The script:

1. finds a Python 3.11+ and checks that it has SQLite full-text search;
2. creates a virtual environment in `.venv/` (a private folder of packages;
   deleting it undoes the install);
3. installs the Python packages from [`pyproject.toml`](../pyproject.toml);
4. lists the external programs it found and the ones it did not, with the exact
   install command for macOS (Homebrew) and Debian/Ubuntu (apt).

It never runs `sudo` and never installs system programs. If it prints an install
command, read it and run it yourself. Options: `--python PATH`, `--venv DIR`,
`--no-extraction`, `--no-duckdb`, `--no-dev`; `scripts/install.sh --help` shows them.

Then, in **every new terminal** where you want to use the tools (this puts
`python` from `.venv/` first; without it, `python3` also runs the core tools, but
not the extraction part):

```bash
cd gta-law
source .venv/bin/activate
```

## 3. Check that it works

```bash
scripts/check.sh
```

It runs the tests, the linter and the privacy scan, and ends with
`ALL CHECKS PASSED`. The privacy scan can also look for your own forbidden terms
(names, case numbers). Put them in a file **outside** this folder, one per line,
and run:

```bash
GTA_PRIVACY_DENYLIST=/path/to/your-terms.txt scripts/check.sh
```

## 4. External programs for your own PDFs and scans

Run only what `install.sh` told you was missing.

| System | Command |
|---|---|
| macOS (Homebrew) | `brew install poppler tesseract tesseract-lang` |
| Debian/Ubuntu | `sudo apt install poppler-utils tesseract-ocr tesseract-ocr-rus tesseract-ocr-eng` |
| optional: `.doc`/`.odt` | macOS `brew install --cask libreoffice`; Debian/Ubuntu `sudo apt install libreoffice-core libreoffice-writer` |

Run `scripts/install.sh` again afterwards (it is safe to repeat) and check that
every line says `ok`. What each program is for, and its licence, is in
[dependencies.md](dependencies.md).

## 5. Try the demo vault

The repository contains a fictional vault in `examples/demo-vault/`. Work on a
copy so that the original stays clean:

```bash
cp -R examples/demo-vault ~/demo-vault
export GTA_VAULT_ROOT=~/demo-vault
python tools/build_court_graph_registry.py --no-duckdb --no-parquet
python tools/build_local_court_index.py --no-duckdb --no-parquet
python tools/obsidian_court_cli.py search "жалоба"
python tools/obsidian_court_cli.py doc DOC-2026-000001
python tools/obsidian_court_cli.py chain CHAIN-2026-000001
python tools/obsidian_court_cli.py deadlines --bucket all
```

You should see three documents for the search, a card for `DOC-2026-000001`, and
three deadlines. To also produce the DuckDB and Parquet copies, run the graph
command again without `--no-duckdb --no-parquet`. Every command is explained in
[tools.md](tools.md). To see the dashboard:

```bash
python tools/run_court_dashboard.py     # prints http://127.0.0.1:8765/
```

## 6. Use your own vault

1. **Make the vault.** Copy the empty template to a private place that is *not*
   inside this repository and not in a public Git repository:

   ```bash
   cp -R templates/vault ~/my-vault
   cp AGENTS.md ~/my-vault/AGENTS.md
   ```

2. **Put your originals in.** Your PDFs, Word files and scans go into
   `~/my-vault/raw/sources/` (or leave them elsewhere and set `GTA_SOURCES_ROOT`).
   The agent never writes under `raw/`.

3. **Tell the tools where things are.** Either export the variables in each
   terminal, or keep them in a `.env` file and load it:

   ```bash
   cp .env.example .env          # .env is ignored by Git
   # edit .env: remove the "#" in front of GTA_VAULT_ROOT and set the path
   set -a; . ./.env; set +a
   ```

   No tool reads `.env` by itself; the last line is what loads it. Every
   variable is explained in [`.env.example`](../.env.example).

4. **Start your agent in the vault**, not in this repository, so that it sees
   your files:

   * **Claude Code:** `cd ~/my-vault`, then run `claude --add-dir ~/gta-law`
     (the second folder lets it run the tools). Claude Code reads `CLAUDE.md`,
     not `AGENTS.md`, so create `~/my-vault/CLAUDE.md` containing the single line
     `Read AGENTS.md first and follow it.`
   * **Codex:** `cd ~/my-vault`, then run `codex`. It reads `AGENTS.md`
     automatically. Allow it to read `~/gta-law` for the tools.
   * **Desktop apps:** open the folder `~/my-vault` as the project, and add
     `gta-law` as a second folder.

   Then ask, in plain words, for what you want. A good first request:
   *"Read AGENTS.md. Check the vault against the template and tell me what is
   missing. Do not change anything under raw/."*

5. **Install the agent skills** (drafting and review rules) as described in
   [skills.md](skills.md#installing-the-skills).

6. **Run the tools on your vault** with the variable set (step 3), for example
   `python ~/gta-law/tools/build_court_graph_registry.py --no-duckdb --no-parquet`
   from inside the activated environment, or let the agent run them.

Rules that matter from day one: never commit real case data to this repository,
keep your vault private, and treat every date the tools print as a prompt to
check the source document, not as a final answer. Running
`scripts/check.sh` before you commit anything to this repository catches the
common leaks.

## 7. When something goes wrong

| Symptom | What to do |
|---|---|
| `Python 3.11 or newer not found` | Install it (step 1) or pass `--python /path/to/python3.12`. |
| `no FTS5` message | Your Python's SQLite lacks full-text search. Use the Homebrew, python.org or distribution Python. |
| `Could not create a virtual environment` on Debian/Ubuntu | `sudo apt install python3-venv`, then run `scripts/install.sh` again. |
| `pip install failed` | Read the log it prints. Usually no network, or a proxy. |
| `converter_missing` from an extraction command | A program from step 4 is missing, or `GTA_*` points to the wrong path. |
| A command says the graph database is missing | Run `build_court_graph_registry.py` first (step 5). |
| Anything strange after an update | Delete `.venv/` and run `scripts/install.sh` again. Your vault is untouched. |

To remove everything this page created: delete the `gta-law` folder (this
includes `.venv/`) and the vault folders you copied. Nothing else was changed on
your machine.

## Verified on

macOS 27.2.1 (arm64), Python 3.14.8, 2026-11-29. Also installed and tested with
Python 3.11.17 and 3.13.16 (`--python`, each in its own virtual environment).
**Not yet run on Linux**: the Debian/Ubuntu commands are the standard package
names and the CI workflow covers Ubuntu, but they have not been run by hand for
this page.

The proof was done from scratch, in an empty temporary directory, from a clone
of this branch (the install and test steps were repeated on the final commit, with
the same results). The commands
below are exactly those that were run (`$WORK` is that empty directory):

```bash
git clone <local copy of the repository> "$WORK/gta-law" && cd "$WORK/gta-law"
scripts/install.sh                      # exit status 0; about 25 seconds
source .venv/bin/activate
python -m pytest                        # 386 passed, 15 subtests passed
scripts/check.sh                        # tests, ruff, privacy scan: ALL CHECKS PASSED
cp -R examples/demo-vault "$WORK/demo"
export GTA_VAULT_ROOT="$WORK/demo"
python tools/build_court_graph_registry.py --no-duckdb --no-parquet
python tools/build_local_court_index.py --no-duckdb --no-parquet
python tools/obsidian_court_cli.py search "жалоба"
python tools/obsidian_court_cli.py doc DOC-2026-000001
python tools/obsidian_court_cli.py chain CHAIN-2026-000001
python tools/obsidian_court_cli.py deadlines --bucket all
python tools/build_court_graph_registry.py        # with DuckDB and Parquet
python tools/obsidian_court_cli.py open DOC-2026-000001 --print-only
```

Results:

| Step | Result |
|---|---|
| install | Python 3.14.8, SQLite 3.53.4 with FTS5; `pdftotext`, `pdftoppm`, `pdfinfo`, `tesseract` with `rus` and `eng` found; LibreOffice and ImageMagick reported missing (optional). Installed MarkItDown 0.1.8, DuckDB 2.0.1, PyYAML 6.0.4, pytest 9.2.0, ruff 0.17.6 |
| tests | 386 passed, 15 subtests passed (about 30 s). Same result on Python 3.11.17 and 3.13.16 |
| `scripts/check.sh` | pytest passed, `ruff`: All checks passed, privacy scan: no findings, `ALL CHECKS PASSED` |
| graph build | 7 documents, 6 relations, 3 deadlines, 6 control actions, 8 file variants; no missing or conflicting rows |
| index build | 7 documents, 8 file variants, 8 source paths |
| `search "жалоба"` | 3 documents: `DOC-2026-000002`, `-000006`, `-000003` |
| `doc DOC-2026-000001` | card with one incoming relation (`REL-2026-000001`, `challenges`) |
| `chain CHAIN-2026-000001` | chain of 4 documents, status `answered_denied` |
| `deadlines --bucket all` | `DL-2026-000001` (response received), `DL-2026-000003` (open), `DL-2026-000002` (awaiting filing confirmation) |
| DuckDB build | `court_graph.duckdb` and 12 Parquet files written |
| missing programs | with `PATH` reduced to the system directories and the stock macOS bash 3.2, `install.sh` listed Poppler and Tesseract as missing and printed `brew install poppler tesseract tesseract-lang` |
