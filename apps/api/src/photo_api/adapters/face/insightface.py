"""InsightFace on onnxruntime. Nothing heavy is imported until the model is first needed."""

# insightface, onnxruntime and cv2 ship without usable type information.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false

import logging
import threading
from typing import Any

from PIL import Image

from photo_api.adapters.face.providers import CPU, choose_providers
from photo_api.core.ports import Face
from photo_api.logs import describe_error

_log = logging.getLogger(__name__)

# Detection and recognition only; skipping the landmark, age and gender models is much faster.
_MODULES = ["detection", "recognition"]


class InsightFaceEngine:
    def __init__(self, *, model_name: str, provider: str, max_image_side: int, det_size: int) -> None:
        self._model_name = model_name
        self._provider = provider
        self._max_image_side = max_image_side
        self._det_size = det_size
        # Any: insightface's FaceAnalysis has no types.
        self._analysis: Any = None
        self._lock = threading.Lock()

    @property
    def model_name(self) -> str:
        return self._model_name

    def load(self) -> None:
        self._loaded()

    def detect_and_embed(self, image: Image.Image) -> list[Face]:
        import cv2
        import numpy as np

        analysis = self._loaded()
        resized = image.convert("RGB")
        resized.thumbnail((self._max_image_side, self._max_image_side), Image.Resampling.LANCZOS)
        found = analysis.get(cv2.cvtColor(np.asarray(resized), cv2.COLOR_RGB2BGR))
        scale_x = image.width / resized.width
        scale_y = image.height / resized.height
        faces: list[Face] = []
        for face in found:
            x1, y1, x2, y2 = (float(value) for value in face.bbox)
            faces.append(
                Face(
                    bbox=(x1 * scale_x, y1 * scale_y, x2 * scale_x, y2 * scale_y),
                    score=float(face.det_score),
                    embedding=tuple(float(value) for value in face.normed_embedding),
                )
            )
        return faces

    def _loaded(self) -> Any:  # noqa: ANN401 - Any: insightface has no types
        with self._lock:
            if self._analysis is None:
                self._analysis = self._build()
            return self._analysis

    def _build(self) -> Any:  # noqa: ANN401 - Any: insightface has no types
        import onnxruntime

        providers = choose_providers(self._provider, onnxruntime.get_available_providers())
        try:
            return self._create(providers)
        except Exception as error:
            if providers[0] == CPU:
                raise
            _log.warning("%s failed, using the CPU: %s", providers[0], describe_error(error))
            return self._create([CPU])

    def _create(self, providers: list[str]) -> Any:  # noqa: ANN401 - Any: insightface has no types
        from insightface.app import FaceAnalysis

        analysis = FaceAnalysis(name=self._model_name, allowed_modules=_MODULES, providers=providers)
        analysis.prepare(ctx_id=-1 if providers[0] == CPU else 0, det_size=(self._det_size, self._det_size))
        _log.info("face model %s running on %s", self._model_name, providers[0])
        return analysis
