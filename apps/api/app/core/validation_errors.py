"""API-wide sanitising of request-validation (422) errors (final closure, F11).

FastAPI's default 422 handler returns each pydantic error's `input`: the
value that failed. For a password that is the password itself, and for an
error at a parent location (for example a missing `username`) it is the
**whole request body**, password included. This handler keeps the same
response shape (`{"detail": [...]}`) and the useful parts of each error
(`loc`, `msg`, `type`, numeric/boolean `ctx` such as `min_length`), and
removes secrets from what is echoed:

- an error whose location names a sensitive field (or comes from a cookie)
  has its `input` replaced by a marker and only non-string `ctx` kept;
- in every other error, values under sensitive keys are replaced, however
  deeply nested in `input`.

Nothing is logged here. Successful responses are not affected.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.status import HTTP_422_UNPROCESSABLE_ENTITY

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


def is_sensitive_name(name: object) -> bool:
    if not isinstance(name, str):
        return False
    normalised = name.strip().lower().replace("-", "_")
    return normalised in _SENSITIVE_EXACT or any(part in normalised for part in _SENSITIVE_PARTS)


def redact_value(value: Any) -> Any:
    """Copy of `value` with every entry under a sensitive key replaced."""
    if isinstance(value, Mapping):
        return {k: (REDACTED if is_sensitive_name(k) else redact_value(v)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(v) for v in value]
    return value


def sanitize_errors(errors: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    clean: list[dict[str, Any]] = []
    for error in errors:
        item = dict(error)
        loc = tuple(item.get("loc") or ())
        sensitive_location = any(is_sensitive_name(part) for part in loc)
        if sensitive_location:
            if "input" in item:
                item["input"] = REDACTED
            ctx = item.get("ctx")
            if isinstance(ctx, Mapping):
                # Keep constraints such as min_length; drop anything textual,
                # which could quote the value.
                item["ctx"] = {k: v for k, v in ctx.items() if isinstance(v, (int, float, bool))}
        elif "input" in item:
            item["input"] = redact_value(item["input"])
        clean.append(item)
    return clean


async def request_validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": jsonable_encoder(sanitize_errors(exc.errors()))},
    )
