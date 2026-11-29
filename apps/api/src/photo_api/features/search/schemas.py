import uuid

from pydantic import BaseModel, ConfigDict

from photo_api.features.search.models import Verdict


class SearchResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    search_id: uuid.UUID
    match_count: int


class Feedback(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: Verdict
    # Required for `not_me`, absent for `missing_photos`.
    photo_id: uuid.UUID | None = None
