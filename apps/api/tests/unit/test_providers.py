import pytest

from photo_api.adapters.face.providers import CPU, choose_providers

GPU = "CUDAExecutionProvider"


@pytest.mark.parametrize(
    ("wanted", "available", "expected"),
    [
        ("auto", [CPU], [CPU]),
        ("auto", ["AzureExecutionProvider", CPU], [CPU]),
        ("auto", [CPU, GPU], [GPU, CPU]),
        ("cpu", [CPU, GPU], [CPU]),
        ("CUDA", [CPU, GPU], [GPU, CPU]),
        ("cuda", [CPU], [CPU]),
        ("nonsense", [CPU, GPU], [CPU]),
    ],
)
def test_choose_providers(wanted: str, available: list[str], expected: list[str]) -> None:
    assert choose_providers(wanted, available) == expected
