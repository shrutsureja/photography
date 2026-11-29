"""Face detection + embeddings (insightface), with optional GPU/accelerator support.

Environment variables (all optional):
  FACE_PROVIDER   auto (default) | cpu | cuda | directml | openvino | rocm
  MAX_IMAGE_SIDE  longest image side used for detection, default 2000
  DET_SIZE        detector input size, default 640 (try 1024 to find smaller faces)
"""
import io
import os

import cv2
import numpy as np
import onnxruntime as ort
from insightface.app import FaceAnalysis
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = None  # your own large photos are fine

WANT = os.getenv("FACE_PROVIDER", "auto").lower()
MAX_SIDE = int(os.getenv("MAX_IMAGE_SIDE", "2000"))
DET = int(os.getenv("DET_SIZE", "640"))

_NAMES = {"cuda": "CUDAExecutionProvider", "rocm": "ROCMExecutionProvider",
          "directml": "DmlExecutionProvider", "openvino": "OpenVINOExecutionProvider"}
_AUTO = ["CUDAExecutionProvider", "ROCMExecutionProvider", "MIGraphXExecutionProvider",
         "DmlExecutionProvider", "OpenVINOExecutionProvider"]
CPU = "CPUExecutionProvider"
_app = None
_forced_cpu = False


def _providers():
    if _forced_cpu or WANT == "cpu":
        return [CPU]
    avail = ort.get_available_providers()
    if WANT == "auto":
        for name in _AUTO:
            if name in avail:
                return [name, CPU]
        return [CPU]
    name = _NAMES.get(WANT)
    if name in avail:
        return [name, CPU]
    print(f"[faces] FACE_PROVIDER={WANT} is not available here (found: {avail}). Using CPU.")
    return [CPU]


def engine_name():
    p = _providers()[0]
    return "CPU" if p == CPU else f"GPU / accelerator ({p.replace('ExecutionProvider', '')})"


def get_app():
    global _app, _forced_cpu
    if _app is None:
        prov = _providers()
        try:
            _app = _build(prov)
        except Exception as ex:
            if prov[0] == CPU:
                raise
            print(f"[faces] {prov[0]} failed ({ex}). Falling back to CPU.")
            _forced_cpu = True
            _app = _build([CPU])
    return _app


def _build(prov):
    # Only detection + recognition are needed (skips landmark/age/gender models: faster)
    app = FaceAnalysis(name="buffalo_l", allowed_modules=["detection", "recognition"], providers=prov)
    app.prepare(ctx_id=-1 if prov[0] == CPU else 0, det_size=(DET, DET))
    print(f"[faces] running on: {prov[0]}")
    return app


def _from_pil(im):
    im.draft("RGB", (MAX_SIDE, MAX_SIDE))  # JPEG: decode at reduced size (much faster for huge files)
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    return cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)


def embeddings_from_bytes(data: bytes):
    try:
        return embeddings_from_image(_from_pil(Image.open(io.BytesIO(data))))
    except Exception:
        return []


def embeddings_from_path(path: str):
    return embeddings_from_image(_from_pil(Image.open(path)))


def embeddings_from_image(img):
    """Returns a list of (face_area, normalized 512-d embedding)."""
    if img is None:
        return []
    out = []
    for f in get_app().get(img):
        x1, y1, x2, y2 = f.bbox
        out.append(((x2 - x1) * (y2 - y1), f.normed_embedding))
    return out
