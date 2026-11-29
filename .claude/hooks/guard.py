"""Deny a few actions that are never right here. Prints a decision only when denying.

A seat belt against mistakes, not a security boundary. Fails closed on unreadable input.
"""

import json
import re
import subprocess
import sys
from pathlib import Path


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


def git(cwd: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, timeout=5, check=False)


def check_file(path: str, cwd: str) -> None:
    name = Path(path).name
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        deny(f"{name} holds secrets and stays out of Claude's hands. Put new variables in .env.example and ask the user.")
    if re.search(r"migrations/\d{4}_[^/]+\.sql$", path):
        target = Path(path) if Path(path).is_absolute() else Path(cwd) / path
        folder = next((str(p) for p in target.parents if p.is_dir()), cwd)
        root = git(folder, "rev-parse", "--show-toplevel").stdout.strip()
        relative = target.relative_to(root) if root and target.is_relative_to(root) else target
        if git(folder, "cat-file", "-e", f"origin/main:{relative}").returncode == 0:
            deny("This migration is already on main. Migrations are append-only: add a new numbered file.")


def check_command(command: str, cwd: str) -> None:
    # Quoted text (commit messages, heredoc bodies) is not a command.
    bare = re.sub(r"<<-?\s*'?\"?(\w+)'?\"?.*?\n\1\b", "", command, flags=re.S)
    bare = re.sub(r"'[^']*'|\"[^\"]*\"", "Q", bare)
    for part in re.split(r"&&|\|\||[;\n|]", bare):
        words = part.split()
        if "git" in words and "push" in words and any(
            w in ("-f", "--force", "--force-with-lease") or w.startswith("+") or w.startswith("--force-with-lease=")
            for w in words
        ):
            deny("Force push is not allowed. Add a new commit instead.")
        if "git" in words and "push" in words and any(w == "main" or w.endswith(":main") for w in words):
            deny("Do not push to main directly. Push a branch and open a PR.")
        if "git" in words and "commit" in words:
            where = words[words.index("-C") + 1] if "-C" in words else cwd
            if "Q" not in where and git(where, "branch", "--show-current").stdout.strip() == "main" and not re.search(
                r"git (?:checkout -b|switch -c)|\bcd ", bare
            ):
                deny("You are on main. Create a branch (or a worktree) and commit there.")
        if words[:1] == ["rm"] and any(re.match(r"-\w*[rR]", w) or w == "--recursive" for w in words) and any(
            w in ("/", "~", ".", "..", "*", "/*", "~/", "$HOME", ".git") for w in words
        ):
            deny("Refusing a recursive delete of a root, home, project or .git folder.")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
        tool, data = payload["tool_name"], payload["tool_input"]
        cwd = payload.get("cwd") or "."
    except (ValueError, KeyError):
        deny("guard.py could not read the tool call, so it was stopped.")
        return
    if tool == "Bash":
        check_command(str(data.get("command", "")), cwd)
    else:
        check_file(str(data.get("file_path") or data.get("notebook_path") or ""), cwd)


main()
