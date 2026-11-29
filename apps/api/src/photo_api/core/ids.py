"""Random identifiers and secrets. Nothing here is derived from a name or a counter."""

import hashlib
import secrets
import uuid

# No 0/o, 1/i/l, so a code can be read aloud and typed on a phone.
_SLUG_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
_CODE_ALPHABET = _SLUG_ALPHABET.upper()


def new_id() -> uuid.UUID:
    return uuid.uuid4()


def random_slug_suffix(length: int = 8) -> str:
    return "".join(secrets.choice(_SLUG_ALPHABET) for _ in range(length))


def random_unlock_code(length: int = 8) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def digest(value: str) -> str:
    """SHA-256 hex. For high-entropy tokens and for keys that must not hold personal data."""
    return hashlib.sha256(value.encode()).hexdigest()
