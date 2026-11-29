import json
import os
import time
from pathlib import Path

import cv2
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from db import get_conn, init_db
import indexer
from faces import embeddings_from_bytes, engine_name

BASE = Path(__file__).parent
THUMBS = BASE / "thumbs"
THUMBS.mkdir(exist_ok=True)

# Cosine distance: 0 = identical. 0.4-0.5 is a good starting range for ArcFace.
DEFAULT_MAX_DISTANCE = float(os.getenv("MAX_DISTANCE", "0.5"))

app = FastAPI(title="Selfie Photo Finder")


@app.on_event("startup")
def startup():
    init_db()


@app.get("/")
def home():
    return FileResponse(BASE / "static" / "index.html")


@app.get("/stats")
def stats():
    with get_conn() as conn:
        photos = conn.execute("SELECT count(*) FROM photos").fetchone()[0]
        faces = conn.execute("SELECT count(*) FROM faces").fetchone()[0]
    return {"photos": photos, "faces": faces, "engine": engine_name()}


@app.post("/search")
async def search(
    selfie: UploadFile = File(...),
    max_distance: float = Form(DEFAULT_MAX_DISTANCE),
    limit: int = Form(500),
):
    max_distance = min(max(max_distance, 0.2), 0.8)
    faces = embeddings_from_bytes(await selfie.read())
    if not faces:
        raise HTTPException(400, "No face found in the selfie. Use a clear, front-facing photo.")
    _, query = max(faces, key=lambda t: t[0])  # largest face

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT photo_id, MIN(dist) AS distance FROM (
                SELECT photo_id, embedding <=> %s AS dist
                FROM faces ORDER BY embedding <=> %s LIMIT %s
            ) t
            WHERE dist < %s
            GROUP BY photo_id ORDER BY distance
            """,
            (query, query, limit, max_distance),
        ).fetchall()
    return {"matches": [{"photo_id": r[0], "distance": float(r[1])} for r in rows]}


def _path(photo_id: int) -> str:
    with get_conn() as conn:
        row = conn.execute("SELECT path FROM photos WHERE id=%s", (photo_id,)).fetchone()
    if not row or not Path(row[0]).exists():
        raise HTTPException(404, "Photo not found")
    return row[0]


@app.get("/img/{photo_id}")
def img(photo_id: int, w: int = 480):
    """Resized copy (cached on disk) so the browser never loads 40 MB originals."""
    if w not in (480, 1600):
        raise HTTPException(400, "w must be 480 or 1600")
    out = THUMBS / f"{photo_id}_{w}.jpg"
    if not out.exists():
        im = cv2.imread(_path(photo_id))
        if im is None:
            raise HTTPException(404, "Photo can't be read")
        h, wd = im.shape[:2]
        s = w / max(h, wd)
        if s < 1:
            im = cv2.resize(im, (int(wd * s), int(h * s)), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(out), im, [cv2.IMWRITE_JPEG_QUALITY, 82])
    return FileResponse(out)


@app.get("/photo/{photo_id}")
def photo(photo_id: int):
    """Original file, as a download."""
    p = _path(photo_id)
    return FileResponse(p, filename=Path(p).name)


SETTINGS = BASE / "settings.json"


@app.get("/settings")
def get_settings():
    try:
        return json.loads(SETTINGS.read_text())
    except Exception:
        return {"photos_dir": os.getenv("PHOTOS_DIR", "")}


@app.post("/index/start")
def index_start(folder: str = Form(...)):
    p = Path(folder.strip().strip('"')).expanduser()
    if not p.is_dir():
        raise HTTPException(400, "That folder wasn't found on the computer running this app. Check the path.")
    try:
        indexer.start(str(p))
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    SETTINGS.write_text(json.dumps({"photos_dir": str(p)}))
    return indexer.status


@app.get("/index/status")
def index_status():
    s = dict(indexer.status)
    if s.get("state") in ("scanning", "running"):
        now = time.time()
        started = s.get("started", now)
        last = s.get("last_ts", started)
        s["elapsed"] = int(now - started)          # live, even between photos
        s["since_last"] = now - last               # seconds since last photo finished
        s["avg"] = (last - started) / s["done"] if s.get("done") else None
    return s


@app.post("/index/cancel")
def index_cancel():
    indexer.cancel()
    return {"ok": True}


IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


@app.get("/fs/list")
def fs_list(path: str = ""):
    """Folder browser for the UI (lists folders on the computer running this app)."""
    if os.name == "nt" and not path.strip():
        import string
        drives = [f"{d}:/" for d in string.ascii_uppercase if Path(f"{d}:/").exists()]
        return {"path": "", "parent": None, "photos": 0,
                "dirs": [{"name": d, "path": d} for d in drives]}
    p = Path(path.strip().strip('"')).expanduser() if path.strip() else Path.home()
    if not p.is_dir():
        p = Path.home()
    p = p.resolve()
    dirs, photos = [], 0
    try:
        for e in sorted(p.iterdir(), key=lambda x: x.name.lower()):
            if e.name.startswith("."):
                continue
            try:
                if e.is_dir():
                    dirs.append({"name": e.name, "path": str(e)})
                elif e.suffix.lower() in IMG_EXTS:
                    photos += 1
            except OSError:
                pass
    except PermissionError:
        raise HTTPException(403, "No permission to open that folder.")
    parent = str(p.parent) if p.parent != p else ("" if os.name == "nt" else None)
    return {"path": str(p), "parent": parent, "dirs": dirs, "photos": photos}
