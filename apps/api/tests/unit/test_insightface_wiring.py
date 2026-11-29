"""The InsightFace adapter against tiny made-up ONNX files, so no model is downloaded.

It proves the wiring: which files load, how the sessions are configured, and the shape of what comes
back. It says nothing about matching quality; `pytest -m model` does that with the real pack.
"""

# onnx and insightface ship without usable type information.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false, reportUnknownVariableType=false
# pyright: reportUnknownArgumentType=false

import math
import os
from pathlib import Path

import numpy as np
import onnx
import pytest
from onnx import TensorProto, helper, numpy_helper
from PIL import Image

from photo_api.adapters.face.insightface import InsightFaceEngine, physical_cores
from photo_api.adapters.face.model_files import find_model_files, recogniser_name
from photo_api.core.ports import EMBEDDING_SIZE

_STRIDES = (8, 16, 32)


def _save(path: Path, graph: onnx.GraphProto) -> None:
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])
    model.ir_version = 10
    onnx.save(model, str(path))


def _detector(path: Path) -> None:
    """Always reports one face in the middle of a 640 px input."""
    outputs: list[tuple[str, np.ndarray[tuple[int, ...], np.dtype[np.float32]]]] = []
    for kind, width in (("score", 1), ("bbox", 4), ("kps", 10)):
        for stride in _STRIDES:
            anchors = (640 // stride) ** 2 * 2
            values = np.zeros((anchors, width), dtype=np.float32)
            if stride == 32:
                middle = (10 * 20 + 10) * 2
                if kind == "score":
                    values[middle] = 0.9
                elif kind == "bbox":
                    values[middle] = 3.0
                else:
                    values[middle] = [-1, -1, 1, -1, 0, 0, -1, 1, 1, 1]
            outputs.append((f"{kind}_{stride}", values))
    nodes = [
        helper.make_node("Constant", [], [name], value=numpy_helper.from_array(values))
        for name, values in outputs
    ]
    graph = helper.make_graph(
        nodes,
        "detector",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, 3, "h", "w"])],
        [helper.make_tensor_value_info(n, TensorProto.FLOAT, list(v.shape)) for n, v in outputs],
    )
    _save(path, graph)


def _recogniser(path: Path) -> None:
    weights = np.random.default_rng(1).standard_normal((3, EMBEDDING_SIZE)).astype(np.float32)
    nodes = [
        helper.make_node("GlobalAveragePool", ["input"], ["pooled"]),
        helper.make_node("Flatten", ["pooled"], ["flat"]),
        helper.make_node("MatMul", ["flat", "weights"], ["product"]),
        helper.make_node("Add", ["product", "bias"], ["output"]),
    ]
    graph = helper.make_graph(
        nodes,
        "recogniser",
        [helper.make_tensor_value_info("input", TensorProto.FLOAT, ["n", 3, 112, 112])],
        [helper.make_tensor_value_info("output", TensorProto.FLOAT, ["n", EMBEDDING_SIZE])],
        [
            numpy_helper.from_array(weights, "weights"),
            numpy_helper.from_array(np.ones((1, EMBEDDING_SIZE), dtype=np.float32), "bias"),
        ],
    )
    _save(path, graph)


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    directory = tmp_path / "models" / "buffalo_m"
    directory.mkdir(parents=True)
    _detector(directory / "det_2.5g.onnx")
    _recogniser(directory / "w600k_r50.onnx")
    # The other files of a real pack. Loading either would fail, because they are not models.
    for unused in ("1k3d68.onnx", "2d106det.onnx", "genderage.onnx"):
        (directory / unused).write_bytes(b"not a model")
    return tmp_path


def test_only_two_files_load_without_the_arena_and_faces_come_back(pack: Path) -> None:
    engine = InsightFaceEngine(
        model_name="buffalo_m", provider="cpu", max_image_side=2000, det_size=640, model_root=str(pack)
    )
    engine.load()

    faces = engine.detect_and_embed(Image.new("RGB", (1280, 1280), (90, 120, 150)))

    assert len(faces) == 1
    assert faces[0].bbox == pytest.approx((448.0, 448.0, 832.0, 832.0), abs=1)
    assert len(faces[0].embedding) == EMBEDDING_SIZE
    assert math.isclose(sum(v * v for v in faces[0].embedding), 1.0, rel_tol=1e-4)
    models = engine._analysis.models  # pyright: ignore[reportPrivateUsage]
    assert sorted(models) == ["detection", "recognition"]
    for model in models.values():
        options = model.session.get_session_options()
        assert options.enable_cpu_mem_arena is False
        assert options.intra_op_num_threads == physical_cores(os.sched_getaffinity(0))


def test_threads_are_counted_per_physical_core_of_the_allowed_cpus(tmp_path: Path) -> None:
    for cpu, siblings in enumerate(["0-1", "0-1", "2-3", "2-3", "4", "5"]):
        topology = tmp_path / f"cpu{cpu}" / "topology"
        topology.mkdir(parents=True)
        (topology / "thread_siblings_list").write_text(siblings)

    assert physical_cores([0, 1, 2, 3], tmp_path) == 2
    assert physical_cores([2, 4, 5], tmp_path) == 3
    assert physical_cores([9], tmp_path) == 0


def test_buffalo_l_and_m_share_a_model_name() -> None:
    assert recogniser_name("buffalo_l") == recogniser_name("buffalo_m") == "w600k_r50"
    assert recogniser_name("buffalo_s") == "buffalo_s"


def test_a_pack_missing_a_file_is_named(tmp_path: Path) -> None:
    (tmp_path / "det_10g.onnx").write_bytes(b"x")

    with pytest.raises(FileNotFoundError, match="w600k"):
        find_model_files(tmp_path)
