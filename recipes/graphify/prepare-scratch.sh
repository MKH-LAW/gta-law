#!/usr/bin/env bash
# Copy only the wiki's Markdown pages into a scratch folder for Graphify.
# Never touches raw/, registry/ or derived/, and never writes into the vault.
#
#   GTA_VAULT_ROOT=/path/to/vault prepare-scratch.sh /path/to/scratch
set -euo pipefail

: "${GTA_VAULT_ROOT:?set GTA_VAULT_ROOT to the vault root}"
dest="${1:?usage: prepare-scratch.sh <scratch-dir>}"
src="$(cd "$GTA_VAULT_ROOT/wiki" && pwd -P)"

vault="$(cd "$GTA_VAULT_ROOT" && pwd -P)"
# Resolve the destination without creating it, so a refused run leaves nothing.
parent="$(cd "$(dirname "$dest")" && pwd -P)"
dest="$parent/$(basename "$dest")"
case "$dest/" in
  "$vault"/*)
    echo "Refusing: the scratch folder is inside the vault." >&2
    exit 2 ;;
esac
if [ -d "$dest" ] && [ -n "$(ls -A "$dest")" ]; then
  echo "Refusing: $dest is not empty." >&2
  exit 2
fi
mkdir -p "$dest"

(cd "$src" && find . -type f -name '*.md' -print0) |
  while IFS= read -r -d '' f; do
    mkdir -p "$dest/$(dirname "$f")"
    cp -p "$src/$f" "$dest/$f"
  done
echo "Copied $(find "$dest" -type f | wc -l | tr -d ' ') pages to $dest"
echo "Text in these pages goes to your assistant's provider if you run /graphify on it."
