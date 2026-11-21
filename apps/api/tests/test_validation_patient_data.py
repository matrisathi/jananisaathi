"""Pre-Week-4 F4: validation errors never echo patient-identifying values.

The F11 sanitiser hid secret-like field names only. A registration error at a
parent location (for example the identity model's age check) carried the
whole identity object, name and ABHA id included, back in the 422 response.
These tests use synthetic values that look like a patient's details and
check that none of them reaches a response body or a log, while the error
still says where, what kind and why.

No database: a small app wired with the same handlers as app.main receives
real requests, and app.main's own wiring is checked separately. Run with
`ENV=development DATABASE_URL_APP=<localhost> DATABASE_URL_MIGRATOR=<localhost>
pytest --noconftest tests/test_validation_patient_data.py` (importing does
not connect).
"""

import logging
import uuid
from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from app.core.validation_errors import (
    REDACTED,
    internal_validation_exception_handler,
    request_validation_exception_handler,
    sanitize_errors,
)
from app.schemas.registration import RegistrationIn

TODAY = date.today()
OLD_LMP = TODAY - timedelta(weeks=60)
DOB = date(1999, 4, 17)

# Synthetic, but shaped like the real thing.
SENSITIVE = {
    "name": "Synthetic Zeta Patient",
    "abha": "91-5555-4444-3333",
    "phone": "+91 98765 43210",
    "phone_digits": "9876543210",
    "address": "House 77, Synthetic Cross Road",
    "village": "Synthvillepura",
    "pin": "560077",
    "emergency": "Synthetic Kin Person",
    "rch": "RCH-SYN-7788",
    "hospital_no": "HOSP-SYN-4411",
    "dob": DOB.isoformat(),
    "lmp": OLD_LMP.isoformat(),
    "note": "Synthetic private clinical note",
}


def _identity(**overrides: object) -> dict:
    identity = {
        "full_name": SENSITIVE["name"],
        "age_precision": "EXACT_DOB",
        "date_of_birth": SENSITIVE["dob"],
        "phone": SENSITIVE["phone"],
        "address_line": SENSITIVE["address"],
        "village": SENSITIVE["village"],
        "pin_code": SENSITIVE["pin"],
        "emergency_contact_name": SENSITIVE["emergency"],
        "rch_mcts_id": SENSITIVE["rch"],
        "abha_id": SENSITIVE["abha"],
        "hospital_registration_number": SENSITIVE["hospital_no"],
    }
    identity.update(overrides)
    return identity


def _body(identity: dict | None = None, **pregnancy: object) -> dict:
    return {
        "facility_id": "f",
        "identity": identity if identity is not None else _identity(),
        "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN", **pregnancy},
    }


# Each case fails validation in a different place: model-level checks (whole
# object as input), field checks, wrong types, and the body-level check.
CASES = {
    "identity_model_check": _body(_identity(age_precision="UNKNOWN")),  # DOB must be empty: whole identity is the input
    "alternate_phone_same": _body(_identity(alternate_phone=SENSITIVE["phone"])),
    "pregnancy_model_check": _body(lmp_date=SENSITIVE["lmp"]),  # more than 44 weeks ago
    "name_wrong_type": _body(_identity(full_name=[SENSITIVE["name"]])),
    "abha_too_long": _body(_identity(abha_id=SENSITIVE["abha"] * 5)),
    "bad_pin": _body(_identity(pin_code=SENSITIVE["village"])),
    "bad_phone": _body(_identity(phone=SENSITIVE["address"])),
    "future_dob": _body(_identity(date_of_birth=(TODAY + timedelta(days=400)).isoformat())),
    "body_model_check": {**_body(), "existing_person_id": SENSITIVE["rch"]},  # both: whole body is the input
    "free_text_wrong_type": _body(registration_source_other={"note": SENSITIVE["note"]}),
}


def _assert_clean(text: str, extra: tuple[str, ...] = ()) -> None:
    for value in (*SENSITIVE.values(), *extra):
        assert value not in text, f"echoed: {value!r}"


# --- a real request through the same handlers -------------------------------------------


class _Out(BaseModel):
    count: int


def _app() -> FastAPI:
    app = FastAPI()
    app.add_exception_handler(RequestValidationError, request_validation_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(ResponseValidationError, internal_validation_exception_handler)
    app.add_exception_handler(ValidationError, internal_validation_exception_handler)

    @app.post("/registrations")
    def register(body: RegistrationIn) -> dict:
        return {"ok": True}

    @app.get("/people/{person_id}")
    def person(person_id: uuid.UUID) -> dict:
        return {"ok": True}

    @app.get("/broken-response", response_model=_Out)
    def broken_response() -> dict:
        return {"count": SENSITIVE["name"]}  # a server bug: the response model rejects it

    @app.get("/broken-internal")
    def broken_internal() -> dict:
        RegistrationIn.model_validate(CASES["identity_model_check"])  # raises inside the endpoint
        return {}

    return app


@pytest.fixture
def client() -> TestClient:
    return TestClient(_app(), raise_server_exceptions=False)


@pytest.mark.parametrize("case", sorted(CASES))
def test_registration_errors_do_not_echo_patient_values(client, case):
    r = client.post("/registrations", json=CASES[case])
    assert r.status_code == 422, r.text
    _assert_clean(r.text)
    detail = r.json()["detail"]
    assert detail, "errors are still reported"
    for error in detail:
        # Still useful: where, what kind, and an explanation.
        assert error["loc"] and error["loc"][0] == "body"
        assert error["type"] and error["msg"]
        if "input" in error:
            assert error["input"] == REDACTED


def test_model_level_error_keeps_its_explanation(client):
    """The case found in review: still explained, no longer echoed."""
    r = client.post("/registrations", json=CASES["identity_model_check"])
    (error,) = r.json()["detail"]
    assert error["loc"] == ["body", "identity"] and error["type"] == "value_error"
    assert "date of birth must be empty" in error["msg"]
    assert error["input"] == REDACTED


def test_enum_error_still_lists_the_allowed_choices(client):
    r = client.post("/registrations", json=_body(_identity(age_precision=SENSITIVE["name"])))
    (error,) = r.json()["detail"]
    assert error["loc"] == ["body", "identity", "age_precision"] and "EXACT_DOB" in error["ctx"]["expected"]
    _assert_clean(r.text)


def test_uuid_errors_do_not_quote_characters_of_the_value(client):
    r = client.get(f"/people/{SENSITIVE['name']}")
    assert r.status_code == 422
    (error,) = r.json()["detail"]
    assert error["msg"] == "Input should be a valid UUID"
    assert "error" not in error.get("ctx", {})
    _assert_clean(r.text)


def test_nothing_identifying_reaches_logs_or_console(client, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    for case in CASES.values():
        client.post("/registrations", json=case)
    out, err = capfd.readouterr()
    for text in (caplog.text, out, err):
        _assert_clean(text)


@pytest.mark.parametrize("path", ["/broken-response", "/broken-internal"])
def test_internal_validation_failures_are_logged_without_values(client, caplog, capfd, path):
    caplog.set_level(logging.DEBUG)
    r = client.get(path)
    assert r.status_code == 500 and r.text == "Internal Server Error"
    out, err = capfd.readouterr()
    for text in (r.text, caplog.text, out, err):
        _assert_clean(text)
    # The log still says what failed, by location and type.
    assert any(rec.name == "app.validation" and path in rec.getMessage() for rec in caplog.records)


def test_the_api_uses_these_handlers():
    from app.main import app

    assert app.exception_handlers[RequestValidationError] is request_validation_exception_handler
    assert app.exception_handlers[ResponseValidationError] is internal_validation_exception_handler
    assert app.exception_handlers[ValidationError] is internal_validation_exception_handler


# --- the sanitiser directly -------------------------------------------------------------------


def test_a_message_that_quotes_a_submitted_value_is_replaced():
    """Defence in depth: a validator that interpolated a value."""
    (error,) = sanitize_errors(
        [{"type": "value_error", "loc": ("body", "identity"), "msg": f"no such person {SENSITIVE['name']}",
          "input": {"full_name": SENSITIVE["name"]}, "ctx": {"error": SENSITIVE["name"]}}]
    )
    assert error == {"type": "value_error", "loc": ("body", "identity"), "msg": "Invalid value", "input": REDACTED, "ctx": {}}


def test_messages_naming_schema_choices_are_kept():
    """Enum-style codes the schema offers are not patient data."""
    msg = "Value error, a result is recorded only for a completed test"
    (error,) = sanitize_errors([{"type": "value_error", "loc": ("body",), "msg": msg, "input": {"status": "COMPLETED", "x": "YES"}}])
    assert error["msg"] == msg
