#!/usr/bin/env bash
# Run the whole local check: tests, lint, privacy scan.
#
# Usage: scripts/check.sh [--no-history] [--scan-only]
#   --no-history  scan the work tree only, not the Git history
#   --scan-only   run only the privacy scan (CI runs tests and lint separately)
#
# Uses ./.venv when it exists (created by scripts/install.sh), otherwise the
# python3 on PATH. Set GTA_PRIVACY_DENYLIST to a file with one forbidden term
# per line to include your own terms in the privacy scan. Keep that file
# outside the repository; it is never committed.
# Exit status: 0 only when every step passes.
set -uo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

HISTORY_ARGS=()
SCAN_ONLY=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --no-history) HISTORY_ARGS=(--no-history) ;;
        --scan-only) SCAN_ONLY=1 ;;
        -h|--help) sed -n '2,12p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $1" >&2; exit 1 ;;
    esac
    shift
done

if [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then PY="$REPO_ROOT/.venv/bin/python"; else PY="python3"; fi
status=0

step() { printf '\n== %s ==\n' "$1"; }

if [[ $SCAN_ONLY -eq 0 ]]; then
    step "pytest"
    "$PY" -m pytest || status=1

    step "ruff"
    "$PY" -m ruff check . || status=1
fi

step "privacy scan"
DENY_ARGS=()
if [[ -n "${GTA_PRIVACY_DENYLIST:-}" ]]; then
    if [[ -f "$GTA_PRIVACY_DENYLIST" ]]; then
        DENY_ARGS=(--denylist "$GTA_PRIVACY_DENYLIST")
    else
        echo "GTA_PRIVACY_DENYLIST is set but not a file: $GTA_PRIVACY_DENYLIST" >&2
        status=1
    fi
else
    echo "(no GTA_PRIVACY_DENYLIST set: scanning with the built-in patterns only)"
fi
# The scanner exits 1 on any finding. Demo PDFs/Word files pass only through
# scripts/privacy/reviewed-binaries.txt (path + sha256), so nothing is filtered here.
"$PY" scripts/privacy/scan_repo.py --root . ${HISTORY_ARGS[@]+"${HISTORY_ARGS[@]}"} ${DENY_ARGS[@]+"${DENY_ARGS[@]}"} || status=1

echo
if [[ $status -eq 0 ]]; then echo "ALL CHECKS PASSED"; else echo "SOME CHECKS FAILED"; fi
exit $status
