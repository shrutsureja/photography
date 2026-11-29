"""Which files of an InsightFace model pack are used, and which packs give comparable embeddings."""

from pathlib import Path

# buffalo_m is buffalo_l's recogniser behind a lighter detector, so their faces can be compared
# and switching between them needs no re-index.
_RECOGNISERS = {"buffalo_l": "w600k_r50", "buffalo_m": "w600k_r50"}


def recogniser_name(pack: str) -> str:
    return _RECOGNISERS.get(pack, pack)


def find_model_files(directory: Path) -> tuple[Path, Path]:
    """The detector (`det_*.onnx`) and the recogniser (`w600k_*.onnx`) of a pack."""
    found: list[Path] = []
    for pattern in ("det_*.onnx", "w600k_*.onnx"):
        matches = sorted(directory.rglob(pattern))
        if len(matches) != 1:
            raise FileNotFoundError(
                f"expected one {pattern} under {directory}, found {len(matches)}. "
                "Delete the folder to download the pack again."
            )
        found.append(matches[0])
    return found[0], found[1]
