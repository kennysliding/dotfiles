# Agent Memory Protocol

## Layers

- **Raw history / archive:** Beacon (local JSONL). Use `beacon traces` or Beacon MCP when available.
- **Semantic memory:** Obsidian notes (tasks, handoffs, projects, memory). No semantic MCP; agents read files directly.
- **Task state:** Obsidian `02-tasks/<task>/task.md` + `handoff.md`.

## Before starting work

1. Read the active task's `task.md` and `handoff.md`.
2. If `brief_status: seed`, expand the brief first: use the title, `## Quick description`, repo and chat context; ask at most 3 clarifying questions; fill `Outcome`, `Context`, `Acceptance criteria`; keep the template sections (`## Sessions`, `## Notes`); set `brief_status: ready`.
3. Set `agent:` in `task.md` to your harness (claude, opencode, codex, cursor, antigravity) and `status: doing`.
4. Read the relevant project and `06-memory/` notes for context.
5. If you need exact history, query Beacon traces (or ask the user).
6. One task per session. If work separates, create a child task folder; do not mix contexts.
7. Multiple tasks may be `doing` at once, each in its own session/agent. Never mix two tasks in one session.

## Before pausing or ending

1. Update `handoff.md`: current state, what was done, what's next, blockers/gotchas, key files, commands, and how to verify.
2. Set `status` and `next_action` in `task.md`.
3. Append a 3–5 line summary to today's daily note under `## Log`.
4. Write a session summary in `07-agent-log/YYYY/MM/<harness>--<slug>.md` from `_templates/session.md`: link the task with `task:`, add it to `sessions:` in `task.md`, and set real start/end times and `outcome`.
5. Propose durable decisions/preferences in `00-inbox/memory-proposals/`; do not edit `06-memory/` directly.

## Rules

- No secrets in the vault. Use environment variables, macOS Keychain, or age-encrypted config.
- Vault path: `~/Vaults/main` (symlink to the real vault).
- Session summaries in `07-agent-log/` are agent-written; nothing generates them automatically.
- If a session is not tied to a task, put notes in `00-inbox/agent/`.
- If the user starts work in chat without a task note, create a seed task folder from `_templates/task.md` + `_templates/handoff.md`, then expand the brief.
