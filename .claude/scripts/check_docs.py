"""Docs check: routes point at real docs, every doc is indexed, changed code has its doc changed.

    python3 .claude/scripts/check_docs.py            # compare with origin/main
A doc that genuinely needs no change: add `Docs: none, <reason>` to a commit message on the branch.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def main() -> int:
    routes = json.loads((ROOT / ".claude/doc-routes.json").read_text())["routes"]
    index = (ROOT / "docs/README.md").read_text()
    problems = [f"route points at a missing doc: {r['doc']}" for r in routes if not (ROOT / r["doc"]).exists()]
    for doc in sorted((ROOT / "docs").rglob("*.md")):
        relative = doc.relative_to(ROOT / "docs").as_posix()
        if relative != "README.md" and relative not in index:
            problems.append(f"not listed in docs/README.md: {relative}")
    for source in (ROOT / "docs").rglob("*.md"):
        for link in re.findall(r"\]\((?!https?:|#)([^)#\s]+)", source.read_text()):
            if not (source.parent / link).exists():
                problems.append(f"broken link in {source.relative_to(ROOT)}: {link}")

    changed = set(git("diff", "--name-only", "origin/main...HEAD").split())
    waived = re.search(r"^Docs: none, \S+", git("log", "--format=%B", "origin/main..HEAD"), re.M)
    if not waived:
        needed: dict[str, str] = {}
        for path in changed:
            best = max(((len(p), r["doc"]) for r in routes for p in r["paths"] if path.startswith(p)), default=None)
            if best and best[1] not in changed:
                needed.setdefault(best[1], path)
        problems += [f"{path} changed but {doc} did not" for doc, path in sorted(needed.items())]

    print("\n".join(problems) or "docs: ok")
    return bool(problems)


sys.exit(main())
