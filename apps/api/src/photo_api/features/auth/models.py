import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: uuid.UUID
    email: str


@dataclass(frozen=True)
class UserCredentials:
    id: uuid.UUID
    email: str
    password_hash: str
