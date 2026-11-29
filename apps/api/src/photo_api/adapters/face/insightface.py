"""InsightFace on onnxruntime. Nothing heavy is imported until the model is first needed."""

# insightface, onnxruntime and cv2 ship without usable type information.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false

import logging
import os
import threading
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from PIL import Image

from photo_api.adapters.face.model_files import find_model_files, recogniser_name
from photo_api.adapters.face.providers import CPU, choose_providers
from photo_api.core.ports import Face
from photo_api.logs import describe_error

_log = logging.getLogger(__name__)

# insightface imports albumentations, which otherwise asks PyPI for a newer version when imported.
# Set here, before anything can import insightface.
os.environ.setdefault("NO_ALBUMENTATIONS_UPDATE", "1")

_CPU_TOPOLOGY = Path("/sys/devices/system/cpu")


def physical_cores(cpus: Iterable[int], topology: Path = _CPU_TOPOLOGY) -> int:
    """How many physical cores these CPUs are on, or 0 where the system does not say.

    onnxruntime starts one thread per core of the whole machine, even where the process may use only part of
    it: limited to four CPUs of sixteen, a photo took four times as long and seven times the CPU.
    """
    try:
        # Hyper-threads of one core list the same siblings.
        return len({(topology / f"cpu{cpu}/topology/thread_siblings_list").read_text() for cpu in cpus})
    except OSError:
        return 0


def _usable_cores() -> int:
    # Linux only, and the only call that sees a container's CPU set.
    if not hasattr(os, "sched_getaffinity"):
        return 0
    return physical_cores(os.sched_getaffinity(0))


class InsightFaceEngine:
    def __init__(
        self,
        *,
        model_name: str,
        provider: str,
        max_image_side: int,
        det_size: int,
        model_root: str = "~/.insightface",
    ) -> None:
        self._pack = model_name
        self._provider = provider
        self._max_image_side = max_image_side
        self._det_size = det_size
        self._model_root = model_root
        # Any: insightface's FaceAnalysis has no types.
        self._analysis: Any = None
        self._lock = threading.Lock()

    @property
    def model_name(self) -> str:
        """What embeddings are comparable under: packs sharing a recogniser share a name."""
        return recogniser_name(self._pack)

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
        import onnxruntime
        from insightface.app import FaceAnalysis
        from insightface.model_zoo.arcface_onnx import ArcFaceONNX
        from insightface.model_zoo.retinaface import RetinaFace
        from insightface.utils import ensure_available

        # Downloads the pack the first time.
        directory = Path(ensure_available("models", self._pack, root=self._model_root))
        detector_file, recogniser_file = find_model_files(directory)
        options = onnxruntime.SessionOptions()
        # The arena keeps the largest allocation forever; without it steady memory is much lower.
        options.enable_cpu_mem_arena = False
        # 0 leaves it to onnxruntime.
        options.intra_op_num_threads = _usable_cores()

        def session(path: Path) -> Any:  # noqa: ANN401 - Any: onnxruntime has no types
            return onnxruntime.InferenceSession(str(path), sess_options=options, providers=providers)

        # FaceAnalysis' constructor loads every file in the pack before dropping the ones not asked
        # for, so it is skipped and given just the detector and the recogniser.
        analysis = FaceAnalysis.__new__(FaceAnalysis)
        detector = RetinaFace(model_file=str(detector_file), session=session(detector_file))
        recogniser = ArcFaceONNX(model_file=str(recogniser_file), session=session(recogniser_file))
        analysis.models = {"detection": detector, "recognition": recogniser}
        analysis.det_model = detector
        analysis.prepare(ctx_id=-1 if providers[0] == CPU else 0, det_size=(self._det_size, self._det_size))
        _log.info("face model %s running on %s", self._pack, providers[0])
        return analysis
