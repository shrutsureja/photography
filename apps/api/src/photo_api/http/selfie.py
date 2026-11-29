"""Reads the `selfie` part of a multipart body into memory.

FastAPI's own file handling spools uploads over 1 MB to a temporary file. A selfie must never touch the
disk, so the body is parsed here instead. BodyLimitMiddleware has already capped its size.
"""

from fastapi import Request
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header

from photo_api.core.errors import InvalidInputError, PayloadTooLargeError
from photo_api.features.search.service import MAX_SELFIE_BYTES

_FIELD = b"selfie"
_MAX_PARTS = 4

OPENAPI_BODY: dict[str, object] = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["selfie"],
                    "properties": {"selfie": {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


class _Collector:
    def __init__(self) -> None:
        self.selfie: bytearray | None = None
        self._field = bytearray()
        self._value = bytearray()
        self._wanted = False
        self._parts = 0

    def part_begin(self) -> None:
        self._parts += 1
        if self._parts > _MAX_PARTS:
            raise InvalidInputError("Send only the selfie.")
        self._wanted = False

    def header_field(self, data: bytes, start: int, end: int) -> None:
        self._field += data[start:end]

    def header_value(self, data: bytes, start: int, end: int) -> None:
        self._value += data[start:end]

    def header_end(self) -> None:
        if bytes(self._field).lower() == b"content-disposition":
            _, options = parse_options_header(bytes(self._value))
            if options.get(b"name") == _FIELD and self.selfie is None:
                self._wanted = True
                self.selfie = bytearray()
        self._field.clear()
        self._value.clear()

    def part_data(self, data: bytes, start: int, end: int) -> None:
        if self._wanted and self.selfie is not None:
            self.selfie += data[start:end]
            if len(self.selfie) > MAX_SELFIE_BYTES:
                raise PayloadTooLargeError("The selfie is larger than 10 MB.")


async def read_selfie(request: Request) -> bytes:
    content_type, options = parse_options_header(request.headers.get("content-type", ""))
    boundary = options.get(b"boundary")
    if content_type != b"multipart/form-data" or not boundary:
        raise InvalidInputError("Send the selfie as multipart/form-data.")
    collector = _Collector()
    parser = MultipartParser(
        boundary,
        {
            "on_part_begin": collector.part_begin,
            "on_header_field": collector.header_field,
            "on_header_value": collector.header_value,
            "on_header_end": collector.header_end,
            "on_part_data": collector.part_data,
        },
    )
    try:
        async for chunk in request.stream():
            parser.write(chunk)
        parser.finalize()
    except MultipartParseError as error:
        raise InvalidInputError("The upload is damaged.") from error
    if not collector.selfie:
        raise InvalidInputError("Attach a picture in the `selfie` field.")
    return bytes(collector.selfie)
