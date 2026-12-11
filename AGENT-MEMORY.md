# Agent memory setup

Current stack:

- **Beacon** — active. Captures agent sessions across Claude Code, Codex, Cursor, OpenCode, VS Code, Antigravity, Copilot CLI and more. Raw JSONL stays local. MCP tools: `search_activity`, `summarize_activity`, `get_activity_event`, etc.
- **Obsidian** — tasks, handoffs, daily notes, dashboards. Agents read/write the vault directly via file tools and the protocol.
- **No semantic MCP** — Basic Memory was tested and removed: its indexer rewrites YAML. Agents read vault files directly.

## Paths

- Vault: `~/Vaults/main` → `~/Untitled/kennysliding/obsidian-vaults`
- Protocol: `~/.config/agent-memory/PROTOCOL.md`
- Beacon data: `~/.beacon/`

## Vault access

- **Claude Code:** `permissions.additionalDirectories` includes `~/Vaults/main` (the `52-claude-vault` script adds it). Verified with `claude -p` reading `task.md` + `handoff.md`.
- **OpenCode:** absolute paths work; the protocol points at `~/Vaults/main`.
- **Codex / Cursor / Antigravity / VS Code:** open the vault folder as an additional workspace, or use absolute paths. Claude's `--add-dir` equivalent may be needed.
- **Beacon MCP:** `search_activity` / `get_activity_event` for episodic recall.

## New machine

1. `chezmoi init --apply https://github.com/kennysliding/dotfiles.git`
2. Restore the age key to `~/.config/chezmoi/key.txt` (backed up in Bitwarden/offline).
3. `git clone git@github.com:kennysliding/obsidian-vaults.git ~/Untitled/kennysliding/obsidian-vaults`
4. `mkdir -p ~/Vaults && ln -sfn ~/Untitled/kennysliding/obsidian-vaults ~/Vaults/main`
5. Clone the raw log archive: `git clone git@github.com:kennysliding/agent-logs.git ~/Archives/agent-logs`
6. `beacon endpoint install --harness auto --service launchd --no-browser` — Local only; do **not** run `beacon endpoint connect`.
7. `beacon endpoint status && beacon mcp doctor`
8. Register Beacon MCP in Claude/Codex if the bootstrap script did not:
   `claude mcp add beacon -- beacon mcp serve --transport stdio`
9. Open Obsidian at the vault.

## R2 archive

- Bucket: **`agent-traces`** (Cloudflare R2, personal account).
- Job: `dev.kenny.agent-archive` — daily at **03:30**, runs `~/.local/bin/agent-archive.sh`.
- Snapshot: age-encrypted tar of `~/.beacon`, `~/.claude/projects`, `~/.claude/settings.json`, `~/.config/agent-memory`, `~/.config/litellm.env`, and the vault.
- Local copies: `~/Archives/agent-traces` (14 days). R2 keeps everything.
- Log: `~/.local/state/agent-archive.log`.
- **Token:** create a long-lived Cloudflare API token with **Account → Workers R2 Storage → Edit**, then put it in `~/.config/agent-archive/r2.env` as:
  ```bash
  export CLOUDFLARE_API_TOKEN="..."
  ```
  The wrangler OAuth token expires in about an hour and is only a manual-run fallback.
- Restore:
  ```bash
  export CLOUDFLARE_API_TOKEN="..."
  wrangler r2 object get agent-traces/2026/12/agent-archive-YYYYMMDD-HHMMSS.tar.gz.age \
    --file /tmp/agent.age --remote
  age -d -i ~/.config/chezmoi/key.txt -o /tmp/agent.tar.gz /tmp/agent.age
  tar -xzf /tmp/agent.tar.gz -C $HOME
  ```
- Trigger a test after adding the token:
  `launchctl kickstart -k gui/$(id -u)/dev.kenny.agent-archive`

## Raw log archive (`agent-logs`)

- **Repo:** private `https://github.com/kennysliding/agent-logs`, cloned at `~/Archives/agent-logs`.
- **Job:** `dev.kenny.agent-logs` — daily at **04:10**, runs `~/.local/bin/agent-logs-sync`.
- **What it stores:** `~/.beacon` runtime/inventory logs, per-harness logs, Beacon state/config.
- **Format:** each file is gzipped and age-encrypted, then stored content-addressed by plaintext sha256 (`objects/<xx>/<sha256>.gz.age`). `manifest.jsonl` maps hashes to source paths and sizes.
- **Index:** the job also regenerates `07-agent-log/beacon-index.md` in the vault.
- **Log:** `~/.local/state/agent-logs-sync.log`.
- **Restore one file:**
  ```bash
  cd ~/Archives/agent-logs
  obj="$(jq -r 'select(.sources[]? | contains("runtime.jsonl.3")) | .stored' manifest.jsonl | head -1)"
  age -d -i ~/.config/chezmoi/key.txt "$obj" | gunzip > /tmp/runtime.jsonl
  ```
- **Signing:** `~/.gitconfig` includes `~/.gitconfig-kennysliding` for `~/Archives/agent-logs/` so commits are signed with `~/.ssh/kennysliding`.
- **Why separate from the vault:** raw logs are large, churn constantly, and contain secrets/client data. The vault keeps notes and summaries; `agent-logs` keeps the encrypted raw record.

## Secrets

This repo is **public**. Do not commit tokens or keys.

- `~/.config/litellm.env` (chmod 600) holds local-only exports; `.zshrc` sources it.
- `~/.config/chezmoi/key.txt` is the age identity — back it up in Bitwarden/offline.
- If a key ever lands in git: **rotate it first**, then purge history and force-push.

## Notes

- Do not put secrets in the vault or in this public repo. Use age/Keychain/Bitwarden.
- Obsidian Git: autosave 10 min, autopush 15 min.
- The task/handoff convention lives in `~/.config/agent-memory/PROTOCOL.md`.
