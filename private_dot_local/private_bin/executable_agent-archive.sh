#!/usr/bin/env bash
# Daily age-encrypted snapshot of agent history + vault, uploaded to Cloudflare R2.
set -euo pipefail

export PATH="$HOME/.local/share/mise/shims:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

# Long-lived Cloudflare API token (R2 Edit) for unattended uploads.
if [ -f "$HOME/.config/agent-archive/r2.env" ]; then
  # shellcheck disable=SC1091
  . "$HOME/.config/agent-archive/r2.env"
fi

# Fallback for a manual run while the wrangler OAuth session is fresh.
if [ -z "${CLOUDFLARE_API_TOKEN:-}" ] && [ -f "$HOME/Library/Preferences/.wrangler/config/default.toml" ]; then
  CLOUDFLARE_API_TOKEN="$(awk -F'"' '/^oauth_token/{print $2}' "$HOME/Library/Preferences/.wrangler/config/default.toml")"
  export CLOUDFLARE_API_TOKEN
fi

if [ -z "${CLOUDFLARE_API_TOKEN:-}" ]; then
  echo "No CLOUDFLARE_API_TOKEN. Put one in ~/.config/agent-archive/r2.env" >&2
  exit 1
fi

RECIPIENT="age1l206nnz59p9acrtsuhtghd680jtr4hmmrz5phg2xvt8yqggyqccqfh0qat"
STAMP="$(date +%Y%m%d-%H%M%S)"
KEY="agent-traces/$(date +%Y/%m)/agent-archive-$STAMP.tar.gz.age"
ARCHIVE_DIR="$HOME/Archives/agent-traces"
LOG="$HOME/.local/state/agent-archive.log"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

mkdir -p "$ARCHIVE_DIR" "$(dirname "$LOG")"
exec >>"$LOG" 2>&1

log() {
  printf '%s %s\n' "$(date '+%Y-%m-%dT%H:%M:%S%z')" "$*"
}

log "starting archive $STAMP"

cd "$HOME"
tar -czf "$TMP/archive.tar.gz" \
  --exclude='.trash' \
  --exclude='Untitled/kennysliding/obsidian-vaults/.git' \
  --exclude='Untitled/kennysliding/obsidian-vaults/.obsidian/workspace*.json' \
  .beacon \
  .claude/projects \
  .claude/settings.json \
  .config/agent-memory \
  .config/litellm.env \
  Untitled/kennysliding/obsidian-vaults

age -r "$RECIPIENT" -o "$ARCHIVE_DIR/$STAMP.tar.gz.age" "$TMP/archive.tar.gz"
log "encrypted local copy: $ARCHIVE_DIR/$STAMP.tar.gz.age"

wrangler r2 object put "$KEY" --file "$ARCHIVE_DIR/$STAMP.tar.gz.age" --remote --content-type application/octet-stream
log "uploaded r2://$KEY"

# Keep two weeks of local encrypted copies; R2 keeps everything.
find "$ARCHIVE_DIR" -maxdepth 1 -name '*.tar.gz.age' -mtime +14 -print -delete

log "done"
