"""Which onnxruntime execution providers to ask for."""

import logging
from collections.abc import Sequence

_log = logging.getLogger(__name__)

CPU = "CPUExecutionProvider"
_BY_NAME = {
    "cuda": "CUDAExecutionProvider",
    "rocm": "ROCMExecutionProvider",
    "directml": "DmlExecutionProvider",
    "openvino": "OpenVINOExecutionProvider",
}
_AUTO_ORDER = (
    "CUDAExecutionProvider",
    "ROCMExecutionProvider",
    "MIGraphXExecutionProvider",
    "DmlExecutionProvider",
    "OpenVINOExecutionProvider",
)


def choose_providers(wanted: str, available: Sequence[str]) -> list[str]:
    """The preferred provider with the CPU as backup. `wanted` is auto, cpu or a name from the table."""
    wanted = wanted.lower()
    if wanted == "cpu":
        return [CPU]
    if wanted == "auto":
        found = next((name for name in _AUTO_ORDER if name in available), None)
        return [found, CPU] if found else [CPU]
    name = _BY_NAME.get(wanted)
    if name is not None and name in available:
        return [name, CPU]
    _log.warning("FACE_PROVIDER=%s is not available (found: %s). Using the CPU.", wanted, list(available))
    return [CPU]
