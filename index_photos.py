"""Usage:
    python index_photos.py                 # uses PHOTOS_DIR from config.py
    python index_photos.py /other/folder   # optional: index a different folder
"""
import sys
from pathlib import Path

import config
from db import get_conn, init_db
from faces import embeddings_from_path

EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def main(folder: str):
    if not Path(folder).is_dir():
        sys.exit(f"Folder not found: {folder}\nSet PHOTOS_DIR in config.py to your photos folder.")
    init_db()
    paths = [p for p in Path(folder).rglob("*") if p.suffix.lower() in EXTS]
    print(f"Found {len(paths)} photos in {folder}")
    with get_conn() as conn:
        for i, p in enumerate(paths, 1):
            row = conn.execute(
                "INSERT INTO photos(path) VALUES (%s) ON CONFLICT DO NOTHING RETURNING id",
                (str(p),),
            ).fetchone()
            if row is None:  # already indexed
                continue
            photo_id = row[0]
            for _, emb in embeddings_from_path(str(p)):
                conn.execute(
                    "INSERT INTO faces(photo_id, embedding) VALUES (%s, %s)",
                    (photo_id, emb),
                )
            print(f"[{i}/{len(paths)}] {p}")
    print("Done.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else config.PHOTOS_DIR)
