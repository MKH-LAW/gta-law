# Dependencies

One page for everything this repository needs, in the order you are likely to
need it. Per-area detail stays in [`tools/DEPENDENCIES.md`](../tools/DEPENDENCIES.md)
and [`extraction/DEPENDENCIES.md`](../extraction/DEPENDENCIES.md); the variables
are in [`.env.example`](../.env.example), [`tools/CONFIG.md`](../tools/CONFIG.md)
and [`extraction/CONFIG.md`](../extraction/CONFIG.md). The packages are declared
in [`pyproject.toml`](../pyproject.toml); [`scripts/install.sh`](../scripts/install.sh)
sets them up.

Licences below were read from the package metadata or the vendor's page and have
**not** been reviewed by a lawyer. Re-check them before you redistribute anything.

## What you get at each level

| Level | You install | You can do |
|---|---|---|
| Core | Python 3.11+ only | Build the graph and the search index, use the terminal CLI, the deadline logic and the dashboard, run the demo vault. Nothing else is imported. |
| `extraction` | Python packages + external programs | Turn PDFs, Word files and scans in `raw/sources/` into Markdown, queue OCR, search the extracted text. |
| `duckdb` | one Python package | A DuckDB and Parquet copy of the graph, and `run_duckdb_sql.py`. Optional: the SQLite files are complete without it. |
| `dev` | pytest, ruff | `scripts/check.sh`, CI. |

`scripts/install.sh` installs all three extras by default; `--no-extraction`,
`--no-duckdb` and `--no-dev` leave one out.

## Python

| Requirement | Version | Why |
|---|---|---|
| Python | 3.11 or newer (suite run on 3.11.17, 3.13.16 and 3.14.8) | everything. `extraction/` is POSIX only (it uses `fcntl`): macOS and Linux, not native Windows. |
| `sqlite3` with FTS5 | SQLite 3.38 or newer | full-text index. The python.org, Homebrew and Debian/Ubuntu builds have it; `install.sh` checks. |
| time-zone data | system tz database | deadline calendar (`GTA_TIMEZONE`) |

### Python packages (extras in `pyproject.toml`)

| Extra | Package | Constraint | Tested | Licence | Used for |
|---|---|---|---|---|---|
| (core) | none | | | | the vault tools use the standard library only |
| `extraction` | PyYAML | `>=6` | 6.0.4 | MIT | front matter in `extraction/full_queue.py` |
| `extraction` | MarkItDown (`[pdf,docx,xlsx,xls]`) | `>=0.1.7,<0.1.9` | 0.1.7, 0.1.8 | MIT | first-choice document conversion; built-in readers take over if it is absent or fails |
| `duckdb` | duckdb | `>=2.0` | 2.0.1 | MIT | DuckDB/Parquet export, `run_duckdb_sql.py` |
| `dev` | pytest | `>=8` | 9.2.0 | MIT | tests |
| `dev` | ruff | `>=0.15` (rule set fixed in `pyproject.toml`) | 0.15.20, 0.17.6 | MIT | lint |
| `dev` | PyYAML | `>=6` | 6.0.4 | MIT | `tests/extraction` imports it |

### Transitive Python packages

Read on 2026-11-29 from the package metadata (`importlib.metadata`) of a fresh
`scripts/install.sh` environment (Python 3.14.8, macOS arm64): what
`markitdown[pdf,docx,xlsx,xls]`, DuckDB, pytest and ruff pull in. None of them is
copyleft in the strong sense (no GPL, LGPL or AGPL package is installed).

| Licence (as declared) | Packages (version) |
|---|---|
| MIT, MIT-0, MIT-CMU | beautifulsoup4 4.15.0, soupsieve 4.1.3, charset-normalizer 3.5.3, cffi 2.1.1, et_xmlfile 2.0.0, iniconfig 2.3.1, markdownify 1.2.4, onnxruntime 1.32.0, openpyxl 3.1.5, pdfminer.six 20260107, pdfplumber 0.11.11, pillow 13.0.0, pluggy 1.7.0, urllib3 2.8.0 |
| BSD (2 or 3 clause) | click 8.5.1, cobble 0.1.4, idna 3.20, lxml 6.2.1, mammoth 1.11.0, numpy 2.5.5 (with bundled permissive parts), pandas 3.1.1, protobuf 7.36.2, pycparser 3.12, Pygments 2.21.0, pypdfium2 5.15.2 (also Apache-2.0), python-dateutil 4.0.0 (BSD or Apache-2.0), python-dotenv 1.2.4, xlrd 2.0.2 |
| Apache-2.0 | magika 0.6.3, requests 2.34.2, flatbuffers 25.12.19, tzdata 2026.6 |
| Dual-licensed | cryptography 50.0.2 (Apache-2.0 or BSD-3-Clause), packaging 26.4 (Apache-2.0 or BSD-2-Clause) |
| Python-licence family | defusedxml 0.7.1 (PSFL), typing_extensions 4.16.0 (PSF-2.0) |
| MPL-2.0 (file-level copyleft) | certifi 2026.11.20: installed as a dependency of `requests`, not modified or redistributed here |

MarkItDown also pulls in a machine-learning file-type detector (`magika`,
`onnxruntime`, `numpy`), which makes a core `extraction` install large. The
declared licences are as reported by the packages themselves; a package's
metadata can be wrong, and none of this was reviewed by a lawyer.

Why MarkItDown stops below 0.1.9: one machine reported 0.1.9 failing on every
`.docx` ("Could not find the body element"). It was not reproduced here, and the
built-in `.docx` reader would take over with a visible warning, but the pin
costs nothing. Raise it once you have tested a newer version. Do not install
`markitdown[all]`: it adds cloud and network converters.

## External programs

These are separate processes. They are **never installed by `install.sh`** (it
does not use `sudo`); it reports what is missing and prints the command for your
system. A missing program is reported by the tools as `converter_missing`, never
skipped silently. The demo vault and the whole test suite need none of them.

| Program | Needed for | Required? | Tested | Licence | macOS (Homebrew) | Debian/Ubuntu (apt) |
|---|---|---|---|---|---|---|
| Poppler: `pdftotext`, `pdftoppm`, `pdfinfo` | PDF text layer, page images, page count | for PDFs | 26.10.0 | GPL-2.0-only or GPL-3.0-only | `brew install poppler` | `sudo apt install poppler-utils` |
| Tesseract | OCR of scanned pages | for scans | 5.5.3 | Apache-2.0 | `brew install tesseract` | `sudo apt install tesseract-ocr` |
| Tesseract languages `rus`, `eng` | Russian and English recognition | for scans | as packaged | Apache-2.0 | `brew install tesseract-lang` | `sudo apt install tesseract-ocr-rus tesseract-ocr-eng` |
| LibreOffice | `.doc` and `.odt` fallback | optional | not exercised | MPL-2.0 (check your build) | `brew install --cask libreoffice` | `sudo apt install libreoffice-core libreoffice-writer` |
| ImageMagick (`magick`) | `--normalize` in portal OCR recovery | optional | not exercised | ImageMagick licence | `brew install imagemagick` | `sudo apt install imagemagick` |
| Obsidian | a nicer way to read the vault | optional | any current | proprietary, see its terms | [obsidian.md](https://obsidian.md) | [obsidian.md](https://obsidian.md) |
| `uv` | run a script with throw-away dependencies | optional | 0.12 | MIT or Apache-2.0 | `brew install uv` | see [docs.astral.sh/uv](https://docs.astral.sh/uv/) |

Poppler is GPL: it is called as a command and never imported or redistributed
from this repository. The same holds for every program in the table. If a
program lives outside `PATH`, point to it with `GTA_PDFTOTEXT`, `GTA_PDFTOPPM`,
`GTA_PDFINFO`, `GTA_TESSERACT`, `GTA_LIBREOFFICE` or `GTA_MAGICK`.

## AI agents (the tool you talk to)

The repository is operated by a coding agent such as Claude Code or Codex. The
agent is not a dependency of the Python code, but the method assumes one: see
[`AGENTS.md`](../AGENTS.md) and [`install.md`](install.md). Each has its own
account, terms and cost; nothing here installs them.

## Optional network services (not dependencies)

Off by default and enabled only by an explicit flag. Document text leaves your
machine when they are used.

| Service | Role | Flag |
|---|---|---|
| Hindsight (a server you operate) | non-canonical retrieval projection | `--allow-network` |
| TypeSafe (hosted API) | advisory document-kind classifier | `--allow-external-document-text` |

Review each service's terms before use. Reranker models that some Hindsight
setups use may carry non-commercial licences; never make one a default.

## Continuous integration

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs the tests, ruff and
the privacy scan on Ubuntu and macOS for Python 3.11 to 3.14, and runs
`scripts/install.sh` on both systems. It uses no secrets and reaches nothing but
the Python package index. It installs none of the external programs, which
proves the suite does not need them.
