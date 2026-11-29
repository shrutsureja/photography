"""Run: python3 .claude/hooks/test_guard.py"""

import json
import subprocess
import sys
from pathlib import Path

GUARD = Path(__file__).with_name("guard.py")
DENY = [
    "rm -rf .git", 'rm -rf ".git"', "rm -rf '.git'", 'rm -rf "$HOME"', "rm -rf ~", 'rm -rf "${HOME}"',
    "rm -rf .git/", "rm -rf ./.git", "rm -r -- .", 'cd x && rm -rf "/"', "true\nrm -rf .git", "echo don't; rm -rf .git",
    "git push --force origin x", 'git push "--force" origin x', "git push origin HEAD:main", 'git push origin "main"',
    "git push origin refs/heads/main", "git push origin +x",
]
ALLOW = [
    "rm -rf .next", 'rm -rf "node_modules"', "git push -u origin chore/x", "git push origin feat/main-page",
    'echo "rm -rf .git"', 'git tag -m "git push --force"', "cat <<'EOF'\nrm -rf .git\nEOF", "rm file.txt",
    "gh pr create --body \"don't git push origin main\"",
]


def denied(command: str) -> bool:
    payload = json.dumps({"tool_name": "Bash", "cwd": "/", "tool_input": {"command": command}})
    result = subprocess.run([sys.executable, str(GUARD)], input=payload, capture_output=True, text=True, check=True)
    return '"deny"' in result.stdout


wrong = [f"should deny: {c!r}" for c in DENY if not denied(c)] + [f"should allow: {c!r}" for c in ALLOW if denied(c)]
print("\n".join(wrong) or f"guard: {len(DENY) + len(ALLOW)} cases ok")
sys.exit(bool(wrong))
