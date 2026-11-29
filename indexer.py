"""Background indexing job with live progress (used by the web UI)."""
import threading
import time
from pathlib import Path

from db import get_conn, init_db
from faces import embeddings_from_path

EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ROOT = Path(__file__).resolve().parent  # never index this project's own files (venv, thumbs)
_lock = threading.Lock()
_cancel = threading.Event()
status = {"state": "idle"}  # idle | scanning | running | done | cancelled | error


def start(folder: str):
    with _lock:
        if status.get("state") in ("scanning", "running"):
            raise RuntimeError("Indexing is already running.")
        _cancel.clear()
        status.clear()
        status.update(state="scanning", folder=folder, found=0, total=0, done=0, skipped=0,
                      new_faces=0, failed=0, errors=[], current="", elapsed=0, eta=None,
                      error=None, started=time.time())
    threading.Thread(target=_run, args=(folder,), daemon=True).start()


def cancel():
    _cancel.set()


def _run(folder: str):
    try:
        init_db()
        with get_conn() as conn:
            existing = {r[0] for r in conn.execute("SELECT path FROM photos")}
            paths = sorted(
                str(p) for p in Path(folder).rglob("*")
                if p.suffix.lower() in EXTS and ROOT not in p.resolve().parents
            )
            todo = [p for p in paths if p not in existing]
            status.update(state="running", found=len(paths), total=len(todo),
                          skipped=len(paths) - len(todo), started=time.time(), last_ts=time.time())
            for p in todo:
                if _cancel.is_set():
                    status["state"] = "cancelled"
                    return
                status["current"] = Path(p).name
                try:
                    embs = embeddings_from_path(p)
                    with conn.transaction():  # photo + its faces saved together
                        pid = conn.execute(
                            "INSERT INTO photos(path) VALUES (%s) RETURNING id", (p,)
                        ).fetchone()[0]
                        for _, e in embs:
                            conn.execute(
                                "INSERT INTO faces(photo_id, embedding) VALUES (%s, %s)", (pid, e))
                    status["new_faces"] += len(embs)
                except Exception as ex:
                    status["failed"] += 1
                    status["errors"] = (status["errors"] + [f"{Path(p).name}: {ex}"])[-5:]
                status["done"] += 1
                status["last_ts"] = time.time()
                el = time.time() - status["started"]
                status["elapsed"] = int(el)
                status["eta"] = int(el / status["done"] * (status["total"] - status["done"]))
            status.update(state="done", current="")
    except Exception as ex:
        status.update(state="error", error=str(ex))
