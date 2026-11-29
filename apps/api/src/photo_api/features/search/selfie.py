"""Which face in a selfie to search with, or why not to search."""

from collections.abc import Sequence

from photo_api.core.ports import Face
from photo_api.features.search.models import Rejection

# A second face this large, relative to the biggest, makes it unclear who is searching.
SECOND_FACE_SHARE = 0.6
# Shortest side of the face box in the decoded selfie. Smaller faces match poorly.
MIN_FACE_SIDE = 80


def _area(face: Face) -> float:
    x1, y1, x2, y2 = face.bbox
    return max(0.0, x2 - x1) * max(0.0, y2 - y1)


def choose_face(faces: Sequence[Face]) -> Face | Rejection:
    if not faces:
        return Rejection.NO_FACE
    ordered = sorted(faces, key=_area, reverse=True)
    largest = ordered[0]
    if len(ordered) > 1 and _area(ordered[1]) >= SECOND_FACE_SHARE * _area(largest):
        return Rejection.MULTIPLE_FACES
    x1, y1, x2, y2 = largest.bbox
    if min(x2 - x1, y2 - y1) < MIN_FACE_SIDE:
        return Rejection.FACE_TOO_SMALL
    return largest
