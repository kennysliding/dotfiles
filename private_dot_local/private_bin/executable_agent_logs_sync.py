#!/usr/bin/env python3
"""Sync Beacon raw logs into the private agent-logs repo and refresh the vault index.

Two outputs:
  1. ~/Archives/agent-logs  -> content-addressed, gzip+age encrypted copies of ~/.beacon
  2. ~/Vaults/main/07-agent-log/beacon-index.md -> compact, human-readable session index

Run by launchd daily (dev.kenny.agent-logs) or by hand:
  ~/.local/bin/agent-logs-sync
"""

import datetime as dt
import fcntl
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

HOME = Path.home()
BEACON = HOME / ".beacon"
REPO = HOME / "Archives" / "agent-logs"
VAULT = HOME / "Vaults" / "main"
INDEX = VAULT / "07-agent-log" / "beacon-index.md"
STATE = HOME / ".local" / "state"
LOCK = STATE / "agent-logs-sync.lock"

RECIPIENT = "age1l206nnz59p9acrtsuhtghd680jtr4hmmrz5phg2xvt8yqggyqccqfh0qat"
AGE = "/opt/homebrew/bin/age"
GIT = "/usr/bin/git"


def now():
    return dt.datetime.now().astimezone()


def iso(value):
    return value.isoformat(timespec="seconds")


def log(message):
    print("%s %s" % (iso(now()), message), flush=True)


def run(cmd, cwd=None, check=True):
    proc = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
    )
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError("%s failed: %s" % (" ".join(str(c) for c in cmd), detail))
    return proc


# ---------------------------------------------------------------------------
# Beacon -> agent-logs repo
# ---------------------------------------------------------------------------


def candidates():
    """Files under ~/.beacon worth keeping. Secrets stay encrypted at rest."""
    found = []

    logs = BEACON / "endpoint" / "logs"
    for path in sorted(logs.glob("runtime.jsonl*")):
        if path.is_file() and not path.name.endswith(".lock"):
            found.append(path)

    inventory = logs / "inventory_state.jsonl"
    if inventory.is_file():
        found.append(inventory)

    for pattern in (
        "*/logs/*.log",
        "*/state.json",
        "endpoint/state/*.json",
    ):
        for path in sorted(BEACON.glob(pattern)):
            if path.is_file():
                found.append(path)

    for name in (
        "telemetry.json",
        "endpoint/install-manifest.json",
        "endpoint/config.json",
        "endpoint/active-sessions.json",
        "endpoint/otelcol.yaml",
        "endpoint/spool/otlp.jsonl",
    ):
        path = BEACON / name
        if path.is_file():
            found.append(path)

    seen = set()
    unique = []
    for path in found:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(path)
    return unique


def kind_of(path):
    if path.name.startswith("runtime.jsonl"):
        return "runtime"
    if path.name == "inventory_state.jsonl":
        return "inventory"
    if path.suffix == ".log":
        return "harness-log"
    if path.suffix in (".json", ".yaml"):
        return "state"
    return "other"


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def encrypt_object(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    handle, gz_path = tempfile.mkstemp(dir=str(destination.parent), suffix=".gz.tmp")
    os.close(handle)
    age_path = gz_path + ".age"
    try:
        with source.open("rb") as fh_in, gzip.open(gz_path, "wb", compresslevel=9) as fh_out:
            shutil.copyfileobj(fh_in, fh_out, length=1024 * 1024)
        run([AGE, "-r", RECIPIENT, "-o", age_path, gz_path])
        os.replace(age_path, destination)
    finally:
        for leftover in (gz_path, age_path):
            try:
                os.unlink(leftover)
            except FileNotFoundError:
                pass


def load_manifest(path):
    entries = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            entry = json.loads(line)
            entries[entry["sha256"]] = entry
    return entries


def write_manifest(path, entries):
    lines = []
    for digest in sorted(entries, key=lambda key: (entries[key]["first_seen"], key)):
        lines.append(json.dumps(entries[digest], sort_keys=True, ensure_ascii=False))
    text = "\n".join(lines) + ("\n" if lines else "")
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def sync_logs():
    if not REPO.is_dir():
        raise RuntimeError("agent-logs repo missing at %s" % REPO)

    manifest_path = REPO / "manifest.jsonl"
    manifest = load_manifest(manifest_path)
    added = 0
    seen = 0

    for source in candidates():
        if source.stat().st_size == 0:
            continue
        digest = sha256_file(source)
        source_rel = str(source.relative_to(BEACON))
        object_rel = "objects/%s/%s.gz.age" % (digest[:2], digest)
        object_path = REPO / object_rel
        entry = manifest.get(digest)

        if entry is None:
            encrypt_object(source, object_path)
            stat = source.stat()
            manifest[digest] = {
                "sha256": digest,
                "stored": object_rel,
                "bytes": stat.st_size,
                "stored_bytes": object_path.stat().st_size,
                "kind": kind_of(source),
                "sources": [source_rel],
                "first_seen": iso(now()),
                "mtime": iso(dt.datetime.fromtimestamp(stat.st_mtime).astimezone()),
            }
            added += 1
        else:
            if source_rel not in entry["sources"]:
                entry["sources"].append(source_rel)
                entry["sources"].sort()
            seen += 1

    write_manifest(manifest_path, manifest)
    log("beacon objects: %d stored, %d new, %d already present" % (len(manifest), added, seen))
    return added


def git_sync(repo, message, branch=None):
    run([GIT, "add", "-A"], cwd=repo)
    changed = run([GIT, "diff", "--cached", "--quiet"], cwd=repo, check=False).returncode != 0
    if changed:
        run([GIT, "commit", "-m", message], cwd=repo)
        log("committed: %s" % message)
    else:
        log("no changes to commit")

    pull = run([GIT, "pull", "--rebase", "--autostash"], cwd=repo, check=False)
    if pull.returncode != 0:
        log("pull skipped/failed: %s" % (pull.stderr.strip().splitlines()[-1] if pull.stderr.strip() else "unknown"))

    push = run([GIT, "push", "origin", branch or "HEAD"], cwd=repo, check=False)
    if push.returncode == 0:
        log("pushed %s" % repo.name)
    else:
        log("push failed: %s" % (push.stderr.strip().splitlines()[-1] if push.stderr.strip() else "unknown"))


# ---------------------------------------------------------------------------
# Beacon -> vault index
# ---------------------------------------------------------------------------


def parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    match = re.match(r"^(.*\.\d{6})\d*([+-]\d{2}:\d{2})$", text)
    if match:
        text = match.group(1) + match.group(2)
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone()


def runtime_files():
    logs = BEACON / "endpoint" / "logs"
    return [
        path
        for path in sorted(logs.glob("runtime.jsonl*"))
        if path.is_file() and not path.name.endswith(".lock")
    ]


def collect_sessions():
    sessions = {}
    for path in runtime_files():
        with path.open("r", errors="replace") as handle:
            for line in handle:
                if not line.startswith("{"):
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue

                harness = (event.get("harness") or {}).get("name") or "unknown"
                session = (event.get("session") or {}).get("id") or "unknown"
                timestamp = parse_timestamp(event.get("timestamp"))
                if timestamp is None:
                    continue

                key = (harness, session)
                item = sessions.get(key)
                if item is None:
                    item = {
                        "first": timestamp,
                        "last": timestamp,
                        "events": 0,
                        "cwds": Counter(),
                        "models": Counter(),
                    }
                    sessions[key] = item
                item["events"] += 1
                if timestamp < item["first"]:
                    item["first"] = timestamp
                if timestamp > item["last"]:
                    item["last"] = timestamp

                cwd = (event.get("session") or {}).get("working_directory")
                if cwd:
                    item["cwds"][cwd] += 1

                model = None
                response = (event.get("gen_ai") or {}).get("response") or {}
                if isinstance(response.get("model"), str):
                    model = response["model"]
                if not model:
                    top = event.get("model")
                    if isinstance(top, dict):
                        model = top.get("name") or top.get("id")
                    elif isinstance(top, str):
                        model = top
                if model:
                    item["models"][model] += 1
    return sessions


def frontmatter(path):
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    data = {}
    for line in text[3:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        data[key.strip()] = value.strip().strip('"').strip("'")
    return data


def session_notes():
    notes = {}
    root = VAULT / "07-agent-log"
    if not root.is_dir():
        return notes
    for path in sorted(root.rglob("*.md")):
        if path.name in ("_index.md", "beacon-index.md"):
            continue
        meta = frontmatter(path)
        session_id = meta.get("session_id")
        if not session_id:
            continue
        notes[session_id] = {
            "path": str(path.relative_to(VAULT).with_suffix("")),
            "task": meta.get("task", ""),
            "model": meta.get("model", ""),
            "outcome": meta.get("outcome", ""),
        }
    return notes


def plain_link(value):
    if not value:
        return ""
    match = re.match(r"\[\[([^|\]]+)(?:\|[^\]]*)?\]\]", value)
    if match:
        return "[[%s]]" % match.group(1)
    return value


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def write_index():
    sessions = collect_sessions()
    notes = session_notes()
    rows = []
    for (harness, session_id), item in sessions.items():
        note = notes.get(session_id, {})
        cwd = item["cwds"].most_common(1)[0][0] if item["cwds"] else ""
        if cwd.startswith(str(HOME)):
            cwd = "~" + cwd[len(str(HOME)) :]
        model = note.get("model") or (item["models"].most_common(1)[0][0] if item["models"] else "")
        rows.append(
            {
                "last": item["last"],
                "harness": harness,
                "session": session_id,
                "events": item["events"],
                "model": model,
                "cwd": cwd,
                "task": plain_link(note.get("task", "")),
                "note": "[[%s]]" % note["path"] if note.get("path") else "",
            }
        )
    rows.sort(key=lambda row: row["last"], reverse=True)

    total_events = sum(row["events"] for row in rows)
    harness_counts = Counter(row["harness"] for row in rows)
    harness_line = " · ".join("%s %d" % (name, count) for name, count in harness_counts.most_common())

    body = [
        "---",
        "type: index",
        "tags: [agent-log, generated]",
        "generated: true",
        "updated: '%s'" % iso(now()),
        "---",
        "# Beacon index",
        "",
        "> Auto-generated by `~/.local/bin/agent-logs-sync` from `~/.beacon`. Do not edit.",
        "> Raw logs are gzip+age encrypted in the private `agent-logs` repo; use `beacon traces` to read them locally.",
        "",
        "**Sessions:** %d · **Events:** %d · **Harnesses:** %s"
        % (len(rows), total_events, harness_line or "none"),
        "",
        "## Sessions",
        "",
        "| Last activity | Harness | Session | Events | Model | CWD | Task | Note |",
        "|---|---|---|---:|---|---|---|---|",
    ]
    for row in rows[:200]:
        body.append(
            "| %s | %s | `%s` | %d | %s | `%s` | %s | %s |"
            % (
                row["last"].strftime("%Y-%m-%d %H:%M"),
                cell(row["harness"]),
                cell(row["session"]),
                row["events"],
                cell(row["model"]),
                cell(row["cwd"]),
                cell(row["task"]),
                cell(row["note"]),
            )
        )

    body += [
        "",
        "## Raw logs",
        "",
        "- Local: `~/.beacon/endpoint/logs/` (`beacon traces` to browse)",
        "- Git: `https://github.com/kennysliding/agent-logs` (private, encrypted)",
        "- Decrypt one object:",
        "",
        "```bash",
        "age -d -i ~/.config/chezmoi/key.txt objects/<xx>/<sha256>.gz.age | gunzip > logs.jsonl",
        "```",
        "",
        "- Manifest: `manifest.jsonl` in the repo (sha256, sizes, source paths, first seen).",
        "",
    ]

    content = "\n".join(body)
    previous = INDEX.read_text(encoding="utf-8") if INDEX.is_file() else ""
    if previous == content:
        log("index unchanged")
        return

    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(content, encoding="utf-8")
    log("index updated: %d sessions, %d events" % (len(rows), total_events))

    relative = str(INDEX.relative_to(VAULT))
    run([GIT, "add", relative], cwd=VAULT)
    changed = run([GIT, "diff", "--cached", "--quiet"], cwd=VAULT, check=False).returncode != 0
    if not changed:
        return
    run([GIT, "commit", "-m", "chore: refresh beacon index", "--", relative], cwd=VAULT)
    log("committed vault index")
    pull = run([GIT, "pull", "--rebase", "--autostash"], cwd=VAULT, check=False)
    if pull.returncode != 0:
        log("vault pull failed: %s" % (pull.stderr.strip().splitlines()[-1] if pull.stderr.strip() else "unknown"))
    push = run([GIT, "push", "origin", "HEAD"], cwd=VAULT, check=False)
    if push.returncode == 0:
        log("pushed vault index")
    else:
        log("vault push failed: %s" % (push.stderr.strip().splitlines()[-1] if push.stderr.strip() else "unknown"))


def main():
    STATE.mkdir(parents=True, exist_ok=True)
    lock_handle = (STATE / "agent-logs-sync.lock").open("w")
    try:
        fcntl.flock(lock_handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("already running")
        return 0

    status = 0
    try:
        added = sync_logs()
        git_sync(REPO, "logs: %s (%d new objects)" % (now().strftime("%Y-%m-%d %H:%M"), added), "main")
    except Exception as error:  # noqa: BLE001 - the index should still refresh
        log("log sync failed: %s" % error)
        status = 1

    try:
        write_index()
    except Exception as error:  # noqa: BLE001
        log("index refresh failed: %s" % error)
        status = 1

    return status


if __name__ == "__main__":
    sys.exit(main())
