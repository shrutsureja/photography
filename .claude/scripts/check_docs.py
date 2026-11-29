"""Docs check: routes point at real docs, every doc is indexed, links work."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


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

    print("\n".join(problems) or "docs: ok")
    return bool(problems)


sys.exit(main())
