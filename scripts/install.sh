#!/usr/bin/env bash
# Set up GTA Law on this machine: virtual environment, Python packages, and a
# report on the external programs. Never uses sudo and never installs system
# packages: it prints the commands for you to run.
#
# Usage: scripts/install.sh [--python PYTHON] [--venv DIR]
#                           [--no-extraction] [--no-duckdb] [--no-dev]
#
#   --python PYTHON   interpreter to use (default: newest 3.14..3.11 on PATH)
#   --venv DIR        virtual environment folder (default: .venv in the repo)
#   --no-extraction   skip PyYAML and MarkItDown (extraction/ will not run)
#   --no-duckdb       skip DuckDB (the SQLite files are complete without it)
#   --no-dev          skip pytest and ruff (scripts/check.sh will not run)
#
# Exit status: 0 when the Python side is ready (missing optional programs are
# reported but do not fail the run), 1 when Python or pip setup failed.
set -euo pipefail

MIN_MINOR=11
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="$REPO_ROOT/.venv"
PYTHON_BIN=""
EXTRAS=("extraction" "duckdb" "dev")

drop_extra() {
    # Written for bash 3.2 (the macOS default): no unguarded empty arrays.
    local keep=() e
    for e in ${EXTRAS[@]+"${EXTRAS[@]}"}; do [[ "$e" == "$1" ]] || keep+=("$e"); done
    EXTRAS=(${keep[@]+"${keep[@]}"})
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --python) PYTHON_BIN="${2:?--python needs a value}"; shift 2 ;;
        --venv) VENV_DIR="${2:?--venv needs a value}"; shift 2 ;;
        --no-extraction) drop_extra extraction; shift ;;
        --no-duckdb) drop_extra duckdb; shift ;;
        --no-dev) drop_extra dev; shift ;;
        -h|--help) sed -n '2,15p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $1 (try --help)" >&2; exit 1 ;;
    esac
done

say() { printf '%s\n' "$*"; }
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------- Python ----
python_ok() {
    "$1" -c "import sys; sys.exit(0 if sys.version_info >= (3, $MIN_MINOR) else 1)" 2>/dev/null
}

if [[ -z "$PYTHON_BIN" ]]; then
    for candidate in python3.14 python3.13 python3.12 python3.11 python3; do
        if command -v "$candidate" >/dev/null 2>&1 && python_ok "$candidate"; then
            PYTHON_BIN="$candidate"
            break
        fi
    done
fi
[[ -n "$PYTHON_BIN" ]] || fail "Python 3.$MIN_MINOR or newer not found. macOS: brew install python. Debian/Ubuntu: sudo apt install python3 python3-venv. Then run this script again."
command -v "$PYTHON_BIN" >/dev/null 2>&1 || fail "Python interpreter not found: $PYTHON_BIN"
python_ok "$PYTHON_BIN" || fail "$PYTHON_BIN is older than Python 3.$MIN_MINOR."
say "Python:  $("$PYTHON_BIN" --version 2>&1) ($(command -v "$PYTHON_BIN"))"

"$PYTHON_BIN" - <<'PY' || fail "This Python's sqlite3 has no FTS5 full-text search, which the index needs. Use the python.org, Homebrew or distribution build."
import sqlite3
con = sqlite3.connect(":memory:")
con.execute("create virtual table t using fts5(x)")
print("SQLite:  %s with FTS5" % sqlite3.sqlite_version)
PY

# ------------------------------------------------------------------ venv ----
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    say "Creating virtual environment: $VENV_DIR"
    "$PYTHON_BIN" -m venv "$VENV_DIR" || fail "Could not create a virtual environment. Debian/Ubuntu: sudo apt install python3-venv, then run this script again."
else
    say "Reusing virtual environment: $VENV_DIR"
fi
VENV_PY="$VENV_DIR/bin/python"
python_ok "$VENV_PY" || fail "$VENV_DIR was created with an older Python. Delete it and run this script again."

PIP_LOG="$(mktemp)"
trap 'rm -f "$PIP_LOG"' EXIT
pip_run() {  # pip_run DESCRIPTION ARGS...: quiet on success, full log on failure
    local what="$1"; shift
    if ! "$VENV_PY" -m pip install "$@" >"$PIP_LOG" 2>&1; then
        cat "$PIP_LOG" >&2
        fail "$what failed (network? see the output above)."
    fi
}
pip_run "pip upgrade" --upgrade pip
if [[ ${#EXTRAS[@]} -gt 0 ]]; then
    SPEC="${EXTRAS[*]}"
    SPEC="[${SPEC// /,}]"
else
    SPEC=""
fi
say "Installing: gta-law$SPEC (this can take a minute)"
pip_run "pip install" --editable "$REPO_ROOT$SPEC"

# ------------------------------------------------------ external programs ----
case "$(uname -s)" in
    Darwin) PLATFORM=mac ;;
    Linux) PLATFORM=linux ;;
    *) PLATFORM=other ;;
esac

MISSING_REQUIRED=()   # needed for PDFs and scans
MISSING_OPTIONAL=()
BREW_PKGS=()
APT_PKGS=()

# have NAME ENV_VAR: the program on PATH, or the full path in ENV_VAR.
have() {
    local override="${!2:-}"
    if [[ -n "$override" ]]; then [[ -x "$override" ]]; else command -v "$1" >/dev/null 2>&1; fi
}
add_pkg() {  # add_pkg brew-name apt-name
    [[ " ${BREW_PKGS[*]:-} " == *" $1 "* ]] || BREW_PKGS+=("$1")
    [[ " ${APT_PKGS[*]:-} " == *" $2 "* ]] || APT_PKGS+=("$2")
}

say ""
say "External programs (never installed by this script):"
for tool in "pdftotext:GTA_PDFTOTEXT" "pdftoppm:GTA_PDFTOPPM" "pdfinfo:GTA_PDFINFO"; do
    name="${tool%%:*}"
    if have "$name" "${tool##*:}"; then say "  ok       $name"; else
        say "  MISSING  $name (Poppler)"; MISSING_REQUIRED+=("$name"); add_pkg poppler poppler-utils
    fi
done

if have tesseract GTA_TESSERACT; then
    say "  ok       tesseract"
    TESS="${GTA_TESSERACT:-tesseract}"
    LANGS="$("$TESS" --list-langs 2>/dev/null || true)"
    for lang in rus eng; do
        if grep -qx "$lang" <<<"$LANGS"; then say "  ok       tesseract language: $lang"; else
            say "  MISSING  tesseract language: $lang"; MISSING_REQUIRED+=("tesseract-$lang")
            add_pkg tesseract-lang "tesseract-ocr-$lang"
        fi
    done
else
    say "  MISSING  tesseract (OCR for scans)"; MISSING_REQUIRED+=(tesseract)
    add_pkg tesseract tesseract-ocr; add_pkg tesseract-lang tesseract-ocr-rus; add_pkg tesseract-lang tesseract-ocr-eng
fi

if have libreoffice GTA_LIBREOFFICE || have soffice GTA_LIBREOFFICE; then say "  ok       libreoffice (.doc/.odt fallback)"; else
    say "  missing  libreoffice (optional: .doc and .odt files)"; MISSING_OPTIONAL+=(libreoffice)
fi
if have magick GTA_MAGICK; then say "  ok       magick (optional)"; else
    say "  missing  magick / ImageMagick (optional: --normalize in OCR recovery)"; MISSING_OPTIONAL+=(magick)
fi
if command -v obsidian >/dev/null 2>&1 || [[ -d /Applications/Obsidian.app ]]; then say "  ok       Obsidian (optional viewer)"; else
    say "  missing  Obsidian (optional: nicer reading; the vault is plain Markdown)"
fi

if [[ ${#MISSING_REQUIRED[@]} -gt 0 ]]; then
    say ""
    say "Missing for PDFs and scanned documents: ${MISSING_REQUIRED[*]}"
    say "Copy the command for your system, read it, and run it yourself:"
    if [[ "$PLATFORM" == mac || "$PLATFORM" == other ]]; then
        say "  macOS (Homebrew):  brew install ${BREW_PKGS[*]}"
    fi
    if [[ "$PLATFORM" == linux || "$PLATFORM" == other ]]; then
        say "  Debian/Ubuntu:     sudo apt install ${APT_PKGS[*]}"
    fi
fi
if [[ ${#MISSING_OPTIONAL[@]} -gt 0 ]]; then
    say ""
    say "Optional extras (only if you need them):"
    for opt in "${MISSING_OPTIONAL[@]}"; do
        case "$opt" in
            libreoffice) say "  libreoffice   macOS: brew install --cask libreoffice   Debian/Ubuntu: sudo apt install libreoffice-core libreoffice-writer" ;;
            magick) say "  magick        macOS: brew install imagemagick   Debian/Ubuntu: sudo apt install imagemagick" ;;
        esac
    done
fi

say ""
say "Done. The tools need no PDF programs for the demo vault and the tests."
say "Activate the environment in each new terminal:"
say "  source \"$VENV_DIR/bin/activate\""
say "Then verify:  scripts/check.sh"
