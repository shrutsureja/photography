import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Photo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    width: int
    height: int
    thumb_url: str
    preview_url: str
    taken_at: datetime | None


class MatchedPhoto(Photo):
    distance: float


class Download(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    url: str
    filename: str
    expires_at: datetime
