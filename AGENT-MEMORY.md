# Agent memory setup

Current stack:

- **Beacon** — active. Captures agent sessions across Claude Code, Codex, Cursor, OpenCode, VS Code, Antigravity, Copilot CLI and more. Raw JSONL stays local. MCP tools: `search_activity`, `summarize_activity`, `get_activity_event`, etc.
- **Obsidian** — tasks, handoffs, daily notes, dashboards. Agents read/write the vault directly via file tools and the protocol.
- **Basic Memory** — installed but **not indexed against the live vault**. Its indexer rewrites YAML (`permalink`, nulls, list style) even with `ensure_frontmatter_on_sync=false`, which is too destructive for hand-formatted notes. Revisit when it can index without mutating files.

## Paths

- Vault: `~/Vaults/main` → `~/Untitled/kennysliding/obsidian-vaults`
- Protocol: `~/.config/agent-memory/PROTOCOL.md`
- Beacon data: `~/.beacon/`
- Basic Memory index: `~/.basic-memory/` (optional; not used on the live vault)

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
5. `beacon endpoint install --harness auto --service launchd --no-browser` — Local only; do **not** run `beacon endpoint connect`.
6. `beacon endpoint status && beacon mcp doctor`
7. Register Beacon MCP in Claude/Codex if the bootstrap script did not:
   `claude mcp add beacon -- beacon mcp serve --transport stdio`
8. Open Obsidian at the vault.

Basic Memory is optional: `uv tool install basic-memory`. Do not `project add` the live vault unless you accept YAML rewrites.

## Secrets

This repo is **public**. Do not commit tokens or keys.

- `~/.config/litellm.env` (chmod 600) holds local-only exports; `.zshrc` sources it.
- `~/.config/chezmoi/key.txt` is the age identity — back it up in Bitwarden/offline.
- If a key ever lands in git: **rotate it first**, then purge history and force-push.

## Notes

- Do not put secrets in the vault or in this public repo. Use age/Keychain/Bitwarden.
- Obsidian Git: autosave 10 min, autopush 15 min.
- The task/handoff convention lives in `~/.config/agent-memory/PROTOCOL.md`.
