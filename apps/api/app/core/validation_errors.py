"""API-wide sanitising of validation errors (F11, extended pre-Week-4 F4).

FastAPI's default 422 handler returns each pydantic error's `input`: the
value that failed. For a password that is the password itself; for an error
at a parent location (a missing field, or a model-level check such as
"give the mother's details") it is the **whole object**, so a registration
error would echo the patient's name, phone, ABHA id, address, dates and
clinical details. Hiding only secret-like field names (the F11 approach) is
not enough for patient data, which has no reliable naming pattern.

The handler therefore keeps the response shape (`{"detail": [...]}`) and the
useful, non-identifying parts of each error:

- `loc`, `type` and `msg` (pydantic's or our own validator's explanation);
- `ctx` constraints: numbers and booleans (`min_length`, `le`, ...) and the
  schema-defined strings `expected` (allowed choices) and `pattern`.

and never echoes what the caller submitted:

- `input` is always replaced by a marker, at every location;
- textual `ctx` such as `error` (which can quote the value) is dropped, and
  at a secret-like location even `expected`/`pattern` are dropped;
- a message that would quote part of the submitted value is replaced by a
  fixed explanation for its error type (pydantic's UUID message quotes the
  offending character; a custom validator could interpolate a value).

Validation failures that are not request errors (a response model that does
not validate, or a pydantic model built inside an endpoint) become a plain
500. They are logged with location and error type only: never the input, and
never the default traceback, whose text includes `input_value=...`.
"""

import logging
import re
from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from pydantic import ValidationError
from starlette.status import HTTP_422_UNPROCESSABLE_ENTITY, HTTP_500_INTERNAL_SERVER_ERROR

logger = logging.getLogger("app.validation")

REDACTED = "[redacted]"
# Matched against lower-cased names with "-" normalised to "_".
_SENSITIVE_PARTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "authorization",
    "cookie",
    "credential",
    "api_key",
    "apikey",
    "private_key",
)
_SENSITIVE_EXACT = frozenset({"otp", "pin"})
# ctx strings that come from the schema, never from the submitted value.
_SCHEMA_CTX_STRINGS = frozenset({"expected", "pattern"})
# Error types whose pydantic message can quote part of the submitted value.
_FIXED_MESSAGES = {
    "uuid_parsing": "Input should be a valid UUID",
    "uuid_type": "Input should be a valid UUID",
}
_GENERIC_MESSAGE = "Invalid value"
# Submitted values searched for in messages (defence in depth: our own
# validators use fixed wording). Short values and enum-style codes such as
# "YES" or "COMPLETED" are skipped: they are choices offered by the schema,
# not something the patient told us, and our messages legitimately name them.
_MIN_FRAGMENT = 4
_CODE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def is_sensitive_name(name: object) -> bool:
    if not isinstance(name, str):
        return False
    normalised = name.strip().lower().replace("-", "_")
    return normalised in _SENSITIVE_EXACT or any(part in normalised for part in _SENSITIVE_PARTS)


def redact_value(value: Any) -> Any:
    """Copy of `value` with every entry under a sensitive key replaced.
    (Kept for callers that log structured data; 422 responses no longer echo
    any input at all.)"""
    if isinstance(value, Mapping):
        return {k: (REDACTED if is_sensitive_name(k) else redact_value(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(v) for v in value]
    return value


def _fragments(value: Any) -> set[str]:
    """Every free-text scalar submitted inside `value` (case kept)."""
    found: set[str] = set()
    stack = [value]
    while stack:
        item = stack.pop()
        if isinstance(item, Mapping):
            stack.extend(item.values())
        elif isinstance(item, (list, tuple, set)):
            stack.extend(item)
        elif isinstance(item, (str, int, float)) and not isinstance(item, bool):
            text = str(item).strip()
            if len(text) >= _MIN_FRAGMENT and not _CODE.match(text):
                found.add(text)
    return found


def _safe_message(error: Mapping[str, Any]) -> str:
    kind = str(error.get("type") or "")
    if kind in _FIXED_MESSAGES:
        return _FIXED_MESSAGES[kind]
    msg = str(error.get("msg") or "")
    if any(fragment in msg for fragment in _fragments(error.get("input"))):
        return _GENERIC_MESSAGE
    return msg


def _safe_ctx(ctx: Mapping[str, Any], *, sensitive_location: bool) -> dict[str, Any]:
    kept: dict[str, Any] = {}
    for key, value in ctx.items():
        if isinstance(value, (int, float, bool)):
            kept[key] = value
        elif not sensitive_location and key in _SCHEMA_CTX_STRINGS and isinstance(value, str):
            kept[key] = value
    return kept


def sanitize_errors(errors: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    clean: list[dict[str, Any]] = []
    for error in errors:
        item = dict(error)
        loc = tuple(item.get("loc") or ())
        sensitive_location = any(is_sensitive_name(part) for part in loc)
        item["msg"] = _safe_message(error)
        if "input" in item:
            item["input"] = REDACTED
        ctx = item.get("ctx")
        if isinstance(ctx, Mapping):
            item["ctx"] = _safe_ctx(ctx, sensitive_location=sensitive_location)
        clean.append(item)
    return clean


def error_summary(errors: Sequence[Mapping[str, Any]]) -> list[str]:
    """Location and type of each error, for logs: no values, no messages."""
    return [
        "{}:{}".format(".".join(str(part) for part in (e.get("loc") or ())), e.get("type")) for e in errors
    ]


def _route(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", None) or "unknown route"


async def request_validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": jsonable_encoder(sanitize_errors(exc.errors()))},
    )


async def internal_validation_exception_handler(request: Request, exc: Exception) -> Response:
    """A response model or an in-endpoint pydantic model failed validation.
    That is a server bug, not the caller's error: plain 500, and a log line
    with the route template, location and type only."""
    errors = exc.errors() if isinstance(exc, (ResponseValidationError, ValidationError)) else []
    logger.error(
        "%s while handling %s %s: %s",
        type(exc).__name__,
        request.method,
        _route(request),
        error_summary(errors),
    )
    return PlainTextResponse("Internal Server Error", status_code=HTTP_500_INTERNAL_SERVER_ERROR)
