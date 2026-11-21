"""F11 (final closure): 422 validation responses never echo passwords,
tokens or other secrets, while keeping useful, non-sensitive feedback.

No database: the requests below fail validation before any handler body
runs, and the unit tests call the sanitiser directly. Synthetic values only.
Run without the DB fixture: `ENV=development DATABASE_URL_APP=<localhost>
DATABASE_URL_MIGRATOR=<localhost> pytest --noconftest <this file>` (the
import-time startup check needs an explicit local configuration; importing
does not connect).
"""

import asyncio
import json
import logging

import pytest
from fastapi.exception_handlers import request_validation_exception_handler as fastapi_default_handler
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.validation_errors import REDACTED, is_sensitive_name, redact_value, sanitize_errors
from app.main import app
from app.schemas.admin import StaffCreate
from app.schemas.auth import LoginRequest

SECRET_PW = "SYNTH-pw-Zq81-not-real"
SECRET_TOKEN = "SYNTH-token-7f3a-not-real"
CSRF = {"X-MatriSathi-Client": "web"}
LOGIN = "/api/v1/auth/login"


def _client() -> TestClient:
    # No `with`: no lifespan; nothing here reaches the database.
    return TestClient(app)


def _detail(response) -> list[dict]:  # type: ignore[no-untyped-def]
    assert response.status_code == 422, response.text
    return response.json()["detail"]


# --- the endpoint: sign-in ---------------------------------------------------------------


def test_missing_username_does_not_echo_the_password_in_the_whole_body_input():
    """The case found in review: an error at a *parent* location carries the
    whole request body as `input`."""
    r = _client().post(LOGIN, json={"password": SECRET_PW}, headers=CSRF)
    detail = _detail(r)
    assert SECRET_PW not in r.text
    (error,) = detail
    # Still useful: which field, what kind of error, a readable message.
    assert error["loc"] == ["body", "username"] and error["type"] == "missing" and error["msg"]


def test_password_of_the_wrong_type_is_redacted_but_the_error_is_kept():
    r = _client().post(LOGIN, json={"username": "synthetic-user", "password": [SECRET_PW]}, headers=CSRF)
    detail = _detail(r)
    assert SECRET_PW not in r.text
    (error,) = detail
    assert error["loc"] == ["body", "password"]
    assert error["type"] == "string_type" and error["msg"]
    assert error["input"] == REDACTED


def test_extra_sensitive_fields_in_the_body_are_not_echoed():
    body = {"password": SECRET_PW, "refresh_token": SECRET_TOKEN, "api_key": SECRET_TOKEN, "nested": {"secret": SECRET_TOKEN}}
    r = _client().post(LOGIN, json=body, headers=CSRF)
    _detail(r)
    assert SECRET_PW not in r.text and SECRET_TOKEN not in r.text


def test_non_sensitive_errors_stay_useful_without_echoing_the_input():
    """Pre-Week-4 F4: no submitted value is echoed any more (patient data has
    no reliable naming pattern); the location, type and explanation remain."""
    r = _client().post(LOGIN, json={"username": 12345, "password": SECRET_PW}, headers=CSRF)
    (error,) = _detail(r)
    assert error["loc"] == ["body", "username"] and error["type"] == "string_type" and error["msg"]
    assert error["input"] == REDACTED
    assert SECRET_PW not in r.text


def test_nothing_secret_reaches_logs_or_console(caplog, capfd):
    caplog.set_level(logging.DEBUG)
    c = _client()
    c.post(LOGIN, json={"password": SECRET_PW}, headers=CSRF)
    c.post(LOGIN, json={"username": "u", "password": [SECRET_PW], "access_token": SECRET_TOKEN}, headers=CSRF)
    out, err = capfd.readouterr()
    for text in (caplog.text, out, err):
        assert SECRET_PW not in text and SECRET_TOKEN not in text


# --- the canary: the default handler would leak (so these tests can fail) ----------------


def _request_validation_error(model, data: dict) -> RequestValidationError:  # type: ignore[no-untyped-def]
    try:
        model.model_validate(data)
    except ValidationError as err:
        errors = [{**e, "loc": ("body", *e["loc"])} for e in err.errors()]
        return RequestValidationError(errors)
    raise AssertionError("expected a validation error")


@pytest.mark.parametrize(
    "model,data",
    [
        (LoginRequest, {"password": SECRET_PW}),
        (StaffCreate, {"organization_id": "o", "username": "abc", "full_name": "x", "password": "short-" + SECRET_PW[:5]}),
    ],
)
def test_default_fastapi_handler_would_leak_and_ours_does_not(model, data):
    secret = data["password"]
    exc = _request_validation_error(model, data)
    leaked = asyncio.run(fastapi_default_handler(None, exc)).body.decode()  # type: ignore[arg-type]
    assert secret in leaked, "canary: the unsanitised default really echoes the secret"

    from app.core.validation_errors import request_validation_exception_handler

    ours = asyncio.run(request_validation_exception_handler(None, exc)).body.decode()  # type: ignore[arg-type]
    assert secret not in ours
    assert json.loads(ours)["detail"], "errors are still reported"


# --- the sanitiser ---------------------------------------------------------------------------


def test_short_admin_password_keeps_the_constraint_but_not_the_value():
    exc = _request_validation_error(
        StaffCreate, {"organization_id": "o", "username": "abc", "full_name": "x", "password": "short-pw-1"}
    )
    (error,) = sanitize_errors(exc.errors())
    assert error["loc"] == ("body", "password")
    assert error["input"] == REDACTED
    assert error["ctx"] == {"min_length": 12}  # still tells the client what is required
    assert "short-pw-1" not in json.dumps(error, default=str)


def test_invalid_role_keeps_its_expected_values_but_not_its_input():
    exc = _request_validation_error(
        StaffCreate,
        {"organization_id": "o", "username": "abc", "full_name": "x", "password": SECRET_PW, "role": "NOT_A_ROLE"},
    )
    (error,) = sanitize_errors(exc.errors())
    assert error["loc"] == ("body", "role") and error["input"] == REDACTED
    assert "expected" in error["ctx"]
    assert SECRET_PW not in json.dumps(sanitize_errors(exc.errors()), default=str)


@pytest.mark.parametrize(
    "loc",
    [
        ("cookie", "access_token"),
        ("cookie", "refresh_token"),
        ("header", "authorization"),
        ("header", "Authorization"),
        ("query", "hub.verify_token"),
        ("body", "new_password"),
        ("body", "credentials", "otp"),
        ("body", "pin"),
    ],
)
def test_tokens_and_credentials_at_any_location_are_redacted(loc):
    (error,) = sanitize_errors([{"type": "string_type", "loc": loc, "msg": "bad", "input": SECRET_TOKEN, "ctx": {"pattern": SECRET_TOKEN, "max_length": 9}}])
    assert error["input"] == REDACTED
    assert error["ctx"] == {"max_length": 9}  # textual ctx could quote the value
    assert error["msg"] == "bad" and error["type"] == "string_type"


def test_redaction_reaches_nested_structures():
    value = {"a": [{"password": SECRET_PW}, {"ok": 1}], "Access-Token": SECRET_TOKEN, "list": [[{"client_secret": "x"}]]}
    assert redact_value(value) == {"a": [{"password": REDACTED}, {"ok": 1}], "Access-Token": REDACTED, "list": [[{"client_secret": REDACTED}]]}


@pytest.mark.parametrize("name", ["username", "full_name", "role", "facility_id", "phone", "pincode_area", "opinion", 3])
def test_ordinary_names_are_not_sensitive(name):
    assert not is_sensitive_name(name)


def test_password_fields_are_hidden_from_model_repr():
    login = LoginRequest(username="u", password=SECRET_PW)
    staff = StaffCreate(organization_id="o", username="abc", full_name="x", password=SECRET_PW)
    for model in (login, staff):
        assert SECRET_PW not in repr(model) and SECRET_PW not in str(model)
    assert login.password == SECRET_PW  # the value itself is unchanged
