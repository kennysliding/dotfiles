# Agent memory setup

This machine uses two tools plus Obsidian:

- **Beacon** — captures agent sessions across Claude Code, Codex, Cursor, OpenCode, VS Code, Antigravity, Copilot CLI and more. Raw JSONL stays local.
- **Basic Memory** — MCP server over the Obsidian vault; agents search/read/write notes.
- **Obsidian** — tasks, handoffs, daily notes, dashboards.

## Paths

- Vault: `~/Vaults/main` → `~/Untitled/kennysliding/obsidian-vaults`
- Protocol: `~/.config/agent-memory/PROTOCOL.md`
- Beacon data: `~/.beacon/`
- Basic Memory index: `~/.basic-memory/`

## New machine

1. `chezmoi init --apply https://github.com/kennysliding/dotfiles.git`
2. Restore the age key to `~/.config/chezmoi/key.txt` (backed up in Bitwarden/offline).
3. `git clone git@github.com:kennysliding/obsidian-vaults.git ~/Untitled/kennysliding/obsidian-vaults`
4. `mkdir -p ~/Vaults && ln -sfn ~/Untitled/kennysliding/obsidian-vaults ~/Vaults/main`
5. `basic-memory project add vault ~/Vaults/main`
6. `beacon endpoint install` — choose **Local**, not Cloud.
7. `basic-memory doctor && beacon traces`
8. Open Obsidian at the vault.

## Secrets

This repo is **public**. Do not commit tokens or keys.

- `~/.config/litellm.env` (chmod 600) holds local-only exports; `.zshrc` sources it.
- `~/.config/chezmoi/key.txt` is the age identity — back it up in Bitwarden/offline.
- If a key ever lands in git: **rotate it first**, then purge history and force-push.

## Notes

- Do not put secrets in the vault or in this public repo. Use age/Keychain/Bitwarden.
- Obsidian Git: autosave 10 min, autopush 15 min.
- The task/handoff convention lives in `~/.config/agent-memory/PROTOCOL.md`.
