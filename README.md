# Selfie Photo Finder (pgvector)

Give a selfie, get every photo you are in. Faces are turned into 512-number
embeddings (insightface / ArcFace) and searched with pgvector (cosine distance).

## Setup (one time)

1. **Postgres with pgvector** - pick one:
   - Docker: `docker compose up -d`
   - No Docker: install PostgreSQL + pgvector, then run once:
     ```sql
     CREATE USER face WITH PASSWORD 'face';
     CREATE DATABASE facesearch OWNER face;
     \c facesearch
     CREATE EXTENSION vector;
     ```
     (Different names? set `DATABASE_URL=postgresql://USER:PASS@HOST:5432/DB`)
2. **Python packages**
   ```bash
   python -m venv venv
   source venv/bin/activate        # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

## Run

```bash
uvicorn app:app --reload
```
Open http://localhost:8000

1. Click **Photo library**, enter your photos folder (e.g. `D:/Photos/2026`), click **Start indexing**. Progress is shown live. Done once; later it only processes new photos.
2. Add a selfie, click **Find my photos**. Use the strictness slider to tune matches.

## Files

| File | Purpose |
|---|---|
| `app.py` | FastAPI server: search, thumbnails, indexing endpoints |
| `indexer.py` | Background indexing job with progress |
| `faces.py` | Face detection and embeddings (insightface) |
| `db.py` | Postgres connection and tables (photos, faces) |
| `static/index.html` | The web UI |
| `index_photos.py`, `config.py` | Optional command-line indexing (not needed with the UI) |
| `docker-compose.yml` | Optional Postgres + pgvector via Docker |

## Notes

- Photos stay where they are; only their paths and face embeddings are stored.
- Only JPG, PNG and WEBP are indexed. Export RAW files to JPEG first.
- Small thumbnails are cached in `thumbs/` the first time you view a photo.
- First run downloads the face model (about 300 MB).
- Faces are biometric data. Get consent before indexing other people's photos.

## Speed and GPU

Indexing is a one-time job. By default it runs on the CPU. The face engine in use is shown in the Photo library window.

Already built in: large JPEGs are decoded at reduced size and only the detector and recognizer models are loaded, which makes indexing much faster than a plain setup.

Choose the engine with the `FACE_PROVIDER` variable (`auto` is the default and uses a GPU if a supported one is installed, otherwise the CPU):

| Hardware | Install (replace the CPU package) | Run with |
|---|---|---|
| NVIDIA | `pip uninstall -y onnxruntime && pip install onnxruntime-gpu` | `FACE_PROVIDER=cuda` |
| Any DirectX 12 GPU on Windows (AMD, Intel, NVIDIA) | `pip uninstall -y onnxruntime && pip install onnxruntime-directml` | `FACE_PROVIDER=directml` |
| Intel CPU / integrated GPU | `pip uninstall -y onnxruntime && pip install onnxruntime-openvino` | `FACE_PROVIDER=openvino` |
| CPU only | nothing | `FACE_PROVIDER=cpu` |

Set the variable before starting: `export FACE_PROVIDER=directml` (Linux/macOS) or `$env:FACE_PROVIDER="directml"` (PowerShell), then `uvicorn app:app --reload`.
If the chosen provider is not available, the app prints a message and uses the CPU.

Other settings: `MAX_IMAGE_SIDE` (default 2000) and `DET_SIZE` (default 640; use 1024 to find small faces in group photos, slower).
