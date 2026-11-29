"""Point Claude at the right doc, by prompt keywords or by the file being edited.

Never blocks: a failure here exits 0 with no output.
"""

import json
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_DOCS = 3


def load_routes() -> list[dict]:
    return json.loads((ROOT / ".claude/doc-routes.json").read_text())["routes"]


def docs_for_prompt(prompt: str) -> list[str]:
    text = prompt.lower()
    scored = []
    for route in load_routes():
        score = sum(bool(re.search(rf"(?<!\w){re.escape(k)}(?:e?s)?(?!\w)", text)) for k in route["keywords"])
        if score:
            scored.append((score, route["doc"]))
    scored.sort(key=lambda pair: -pair[0])
    return [doc for _, doc in scored[:MAX_DOCS]]


def docs_for_path(path: str) -> list[str]:
    """Most specific matching route only."""
    best = max(
        ((len(p), r["doc"]) for r in load_routes() for p in r["paths"] if path.startswith(p)),
        default=None,
    )
    return [best[1]] if best else []


def first_time(session: str, doc: str) -> bool:
    """Each doc is mentioned once per session for edits, so the reminder stays cheap."""
    key = re.sub(r"\W", "_", f"{session}-{doc}")
    marker = Path(tempfile.gettempdir()) / f"photo-docs-{os.getuid()}-{key}"
    if marker.exists():
        return False
    marker.touch()
    return True


def main() -> None:
    mode, payload = sys.argv[1], json.load(sys.stdin)
    if mode == "prompt":
        docs = docs_for_prompt(str(payload.get("prompt", "")))
        if docs:
            print("Docs first. Before reading source, read: " + ", ".join(docs) + ". Code wins; fix the doc if it is wrong.")
        return

    raw = payload.get("tool_input", {}).get("file_path", "")
    cwd = Path(payload.get("cwd", ROOT))
    path = None
    for base in (ROOT, cwd, *cwd.parents):
        try:
            path = str(Path(raw).relative_to(base))
        except ValueError:
            continue
        if docs_for_path(path):
            break
    session = str(payload.get("session_id", ""))
    docs = [d for d in docs_for_path(path or "") if first_time(session, d)]
    if docs:
        note = f"{path} is documented in {docs[0]}. Read it if you have not, and update it in this PR if behaviour changes."
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": note}}))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # a broken reminder must never block work
        print(f"doc_router: {error}", file=sys.stderr)
    sys.exit(0)
