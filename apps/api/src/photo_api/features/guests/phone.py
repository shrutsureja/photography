import re

from photo_api.core.errors import InvalidInputError

_SEPARATORS = re.compile(r"[\s\-().]")
_DIGITS = re.compile(r"^\+?\d{7,15}$")
_INDIAN_MOBILE = re.compile(r"^0?([6-9]\d{9})$")


def normalise_phone(raw: str) -> str:
    """One spelling per number, so a returning guest is recognised. Indian mobiles get +91."""
    compact = _SEPARATORS.sub("", raw)
    if not _DIGITS.match(compact):
        raise InvalidInputError("That does not look like a phone number.", code="invalid_phone")
    local = _INDIAN_MOBILE.match(compact)
    return f"+91{local.group(1)}" if local else compact
