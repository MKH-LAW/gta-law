#!/usr/bin/env bash
# Project a vault into a Hindsight server you run (this recipe's compose).
#
# This is a thin wrapper around the toolkit's own queue: `prepare` is local;
# `feed` sends the text of your Markdown to the server and needs
# --allow-network. Hindsight stays a non-canonical search projection: the vault
# is the evidence, and a hit must be opened in the vault before it is relied on.
#
# Environment:
#   GTA_VAULT_ROOT           vault root (required)
#   GTA_HINDSIGHT_API_KEY    same value as HINDSIGHT_API_TENANT_API_KEY
#   GTA_HINDSIGHT_URL        default http://127.0.0.1:8888/v1/default/banks
#   GTA_HINDSIGHT_BANK       default gta-law
#   GTA_HINDSIGHT_ALLOW_REMOTE=1   needed for any host other than loopback
set -euo pipefail

: "${GTA_VAULT_ROOT:?set GTA_VAULT_ROOT to the vault root}"
: "${GTA_HINDSIGHT_API_KEY:?set GTA_HINDSIGHT_API_KEY}"
export GTA_HINDSIGHT_URL="${GTA_HINDSIGHT_URL:-http://127.0.0.1:8888/v1/default/banks}"

host="$(python3 -I -c 'import sys,urllib.parse as u; print(u.urlparse(sys.argv[1]).hostname or "")' "$GTA_HINDSIGHT_URL")"
case "$host" in
  127.0.0.1|localhost|::1) ;;
  *)
    if [ "${GTA_HINDSIGHT_ALLOW_REMOTE:-0}" != "1" ]; then
      echo "Refusing: $host is not this machine. Document text would leave it." >&2
      echo "Set GTA_HINDSIGHT_ALLOW_REMOTE=1 only for a server you operate." >&2
      exit 2
    fi
    ;;
esac

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$repo"

echo "1/2 prepare (local): export vault Markdown into the queue"
python3 -m extraction.full_queue prepare

echo "2/2 feed: sending vault text to $host"
python3 -m extraction.full_queue feed --allow-network
