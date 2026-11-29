"""Deny a few actions that are never right here. Prints a decision only when denying.

A seat belt against mistakes, not a security boundary. Fails closed on unreadable input.
"""

import json
import re
import shlex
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


def split_commands(command: str) -> list[list[str]]:
    """Words of each simple command. Quotes are resolved, so a quoted message stays one word."""
    bare = re.sub(r"<<-?\s*(['\"]?)(\w+)\1.*?\n\s*\2\b", "", command, flags=re.S)
    lexer = shlex.shlex(bare, posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError:  # unbalanced quote: check the raw words rather than nothing
        words = re.findall(r"[;&|()\n]+|[^\s;&|()]+", bare.replace("'", "").replace('"', ""))
    commands: list[list[str]] = [[]]
    for word in words:
        if re.fullmatch(r"[;&|()\n]+", word):
            commands.append([])
        else:
            commands[-1].append(word)
    return commands


def is_critical_path(word: str) -> bool:
    cleaned = re.sub(r"^\./(?=.)", "", word.rstrip("/")) or "/"
    return cleaned in ("/", "~", ".", "..", "*", "/*", "$HOME", "${HOME}", "$PWD", "${PWD}", ".git") or cleaned.endswith("/.git")


def check_command(command: str, cwd: str) -> None:
    commands = split_commands(command)
    changes_branch = any(w[:1] == ["cd"] or w[:3] in (["git", "checkout", "-b"], ["git", "switch", "-c"]) for w in commands)
    for words in commands:
        if "git" in words and "push" in words:
            if any(w in ("-f", "--force") or w.startswith(("+", "--force-with-lease")) for w in words):
                deny("Force push is not allowed. Add a new commit instead.")
            if any(w in ("main", "refs/heads/main") or w.endswith((":main", ":refs/heads/main")) for w in words):
                deny("Do not push to main directly. Push a branch and open a PR.")
        if "git" in words and "commit" in words and not changes_branch:
            where = words[words.index("-C") + 1] if "-C" in words[:-1] and words.index("-C") < words.index("commit") else cwd
            if git(where, "branch", "--show-current").stdout.strip() == "main":
                deny("You are on main. Create a branch (or a worktree) and commit there.")
        recursive = any(re.match(r"-\w*[rR]", w) or w == "--recursive" for w in words)
        if words[:1] == ["rm"] and recursive and any(is_critical_path(w) for w in words[1:]):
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
