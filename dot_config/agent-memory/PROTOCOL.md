# Agent Memory Protocol

## Layers

- **Raw history / archive:** Beacon (local JSONL). Use `beacon traces` or Beacon MCP when available.
- **Semantic memory:** Obsidian notes (tasks, handoffs, projects, memory). Basic Memory is installed but not indexed against the live vault.
- **Task state:** Obsidian `02-tasks/<task>/task.md` + `handoff.md`.

## Before starting work

1. Read the active task's `task.md` and `handoff.md`.
2. Set `agent:` in `task.md` to your harness (claude, opencode, codex, cursor, antigravity) and `status: doing`.
3. Read the relevant project and `06-memory/` notes for context.
4. If you need exact history, query Beacon traces (or ask the user).
5. One task per session. If work separates, create a child task folder; do not mix contexts.
6. Multiple tasks may be `doing` at once, each in its own session/agent. Never mix two tasks in one session.

## Before pausing or ending

1. Update `handoff.md`: current state, what was done, what's next, blockers/gotchas, key files, commands, and how to verify.
2. Set `status` and `next_action` in `task.md`.
3. Append a 3–5 line summary to today's daily note under `## Log`.
4. Propose durable decisions/preferences in `00-inbox/memory-proposals/`; do not edit `06-memory/` directly.
5. Never edit `07-agent-log/` directly; it is collector-owned.

## Rules

- No secrets in the vault. Use environment variables, macOS Keychain, or age-encrypted config.
- Vault path: `~/Vaults/main` (symlink to the real vault).
- Generated files are collector-owned; do not overwrite their generated regions.
- If a session is not tied to a task, put notes in `00-inbox/agent/`.
