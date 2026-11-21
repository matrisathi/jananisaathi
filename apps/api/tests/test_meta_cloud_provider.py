"""RELIABILITY-02 (Week 1-3 audit P1-5): unit tests for the real WhatsApp
adapter, MetaCloudProvider.

Every request goes to an in-process httpx.MockTransport: nothing leaves the
machine, no real credentials, numbers or patient data are used, and no
message is ever sent. The base URL is a reserved .invalid host so that even
a mistake could not reach the provider.
"""

import hashlib
import hmac
import inspect
import json
import logging
import traceback
from collections.abc import Callable

import httpx
import pytest

from app.core.config import Settings
from app.services.messaging.provider import (
    MessagingProvider,
    ProviderError,
    MetaCloudProvider,
    ProviderNotConfigured,
    ProviderPermanentError,
    ProviderTransientError,
    ProviderUnknownOutcome,
    build_provider,
    verify_signature,
)
from tests.messaging_helpers import FakeProvider

BASE = "https://graph.provider.invalid/v21.0"
PHONE_ID = "SYNTHETIC-PHONE-ID"
TOKEN = "synthetic-token-NOT-REAL-1234567890"
TO = "919000000999"  # synthetic number in the provider's format
BODY_TEXT = "Synthetic reply text for a test"


def _provider(handler: Callable[[httpx.Request], httpx.Response]) -> tuple[MetaCloudProvider, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.Client(transport=httpx.MockTransport(record))
    return MetaCloudProvider(BASE, PHONE_ID, TOKEN, client=client), seen


def _ok(message_id: str = "wamid.SYNTH1") -> Callable[[httpx.Request], httpx.Response]:
    return lambda _req: httpx.Response(200, json={"messaging_product": "whatsapp", "messages": [{"id": message_id}]})


def _raise(exc: Exception) -> Callable[[httpx.Request], httpx.Response]:
    def handler(_req: httpx.Request) -> httpx.Response:
        raise exc

    return handler


def _no_secrets(err: Exception) -> None:
    text = str(err)
    for secret in (TOKEN, TO, BODY_TEXT, "Synthetic Mother"):
        assert secret not in text


# --- request construction --------------------------------------------------------------


def test_template_request_shape_url_and_auth_header():
    p, seen = _provider(_ok("wamid.T1"))
    result = p.send_template(TO, "rem_min_en", "en", ["Synthetic Facility", "1 Dec"])
    assert result.provider_message_id == "wamid.T1"
    (req,) = seen
    assert req.method == "POST"
    assert str(req.url) == f"{BASE}/{PHONE_ID}/messages"
    assert req.headers["Authorization"] == f"Bearer {TOKEN}"
    assert req.headers["Content-Type"] == "application/json"
    assert json.loads(req.content) == {
        "messaging_product": "whatsapp",
        "to": TO,
        "type": "template",
        "template": {
            "name": "rem_min_en",
            "language": {"code": "en"},
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {"type": "text", "text": "Synthetic Facility"},
                        {"type": "text", "text": "1 Dec"},
                    ],
                }
            ],
        },
    }


def test_template_without_parameters_has_no_components():
    p, seen = _provider(_ok())
    p.send_template(TO, "fu_min_hi", "hi", [])
    payload = json.loads(seen[0].content)
    assert payload["template"] == {"name": "fu_min_hi", "language": {"code": "hi"}}


def test_text_request_shape_never_previews_links():
    p, seen = _provider(_ok("wamid.X2"))
    assert p.send_text(TO, BODY_TEXT).provider_message_id == "wamid.X2"
    assert json.loads(seen[0].content) == {
        "messaging_product": "whatsapp",
        "to": TO,
        "type": "text",
        "text": {"body": BODY_TEXT, "preview_url": False},
    }


def test_trailing_slash_in_base_url_is_normalised():
    seen: list[httpx.Request] = []
    client = httpx.Client(transport=httpx.MockTransport(lambda r: (seen.append(r), _ok()(r))[1]))
    MetaCloudProvider(BASE + "/", PHONE_ID, TOKEN, client=client).send_text(TO, BODY_TEXT)
    assert str(seen[0].url) == f"{BASE}/{PHONE_ID}/messages"


def test_provider_id_is_returned_as_a_string():
    p, _ = _provider(lambda _r: httpx.Response(200, json={"messages": [{"id": 12345}]}))
    assert p.send_text(TO, BODY_TEXT).provider_message_id == "12345"


# --- response and error mapping --------------------------------------------------------


@pytest.mark.parametrize("status", [429, 503])
def test_rate_limit_and_unavailable_are_retryable(status):
    p, _ = _provider(lambda _r: httpx.Response(status, json={"error": {"code": 4}}))
    with pytest.raises(ProviderTransientError) as err:
        p.send_text(TO, BODY_TEXT)
    _no_secrets(err.value)


@pytest.mark.parametrize("status", [500, 502, 504])
def test_other_server_errors_are_unknown_outcome_never_retried(status):
    p, _ = _provider(lambda _r: httpx.Response(status, text="upstream"))
    with pytest.raises(ProviderUnknownOutcome) as err:
        p.send_template(TO, "rem_min_en", "en", ["x"])
    _no_secrets(err.value)


@pytest.mark.parametrize("status,code", [(401, 190), (403, 10), (400, 131026), (404, 100)])
def test_auth_and_request_errors_are_permanent_and_carry_only_the_code(status, code):
    p, _ = _provider(
        lambda _r: httpx.Response(status, json={"error": {"code": code, "message": f"bad token {TOKEN} for {TO}"}})
    )
    with pytest.raises(ProviderPermanentError) as err:
        p.send_text(TO, BODY_TEXT)
    assert str(err.value) == f"provider refused ({status} code {code})"
    _no_secrets(err.value)


def test_permanent_error_with_a_non_json_body():
    p, _ = _provider(lambda _r: httpx.Response(400, text="<html>nope</html>"))
    with pytest.raises(ProviderPermanentError) as err:
        p.send_text(TO, BODY_TEXT)
    assert str(err.value) == "provider refused (400)"


@pytest.mark.parametrize(
    "exc",
    [httpx.ConnectError("refused"), httpx.ConnectTimeout("connect timeout")],
)
def test_connection_failures_are_retryable(exc):
    p, _ = _provider(_raise(exc))
    with pytest.raises(ProviderTransientError):
        p.send_text(TO, BODY_TEXT)


@pytest.mark.parametrize(
    "exc",
    [httpx.ReadTimeout("read timeout"), httpx.WriteTimeout("write timeout"), httpx.RemoteProtocolError("dropped")],
)
def test_timeouts_after_sending_are_unknown_outcome(exc):
    """The provider may have accepted it: never retried, so never sent twice."""
    p, _ = _provider(_raise(exc))
    with pytest.raises(ProviderUnknownOutcome):
        p.send_text(TO, BODY_TEXT)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="not json"),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"messages": []}),
        httpx.Response(200, json={"messages": [{}]}),
        httpx.Response(200, json={"messages": "oops"}),
        httpx.Response(200, json=["unexpected"]),
    ],
)
def test_success_without_a_message_id_is_unknown_outcome(response):
    p, _ = _provider(lambda _r: response)
    with pytest.raises(ProviderUnknownOutcome, match="no message id"):
        p.send_text(TO, BODY_TEXT)


def test_default_client_has_bounded_timeouts():
    p = MetaCloudProvider(BASE, PHONE_ID, TOKEN)
    try:
        assert p.client.timeout.connect == 5.0
        assert p.client.timeout.read == 15.0
    finally:
        p.client.close()


# --- media download ----------------------------------------------------------------------


def _media_handler(meta_status: int = 200, info: dict | None = None, file_status: int = 200, data: bytes = b"\xff\xd8synthetic"):
    info = {"url": "https://media.provider.invalid/file/1", "mime_type": "image/jpeg", "file_size": len(data)} if info is None else info

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "graph.provider.invalid":
            return httpx.Response(meta_status, json=info)
        return httpx.Response(file_status, content=data)

    return handler


def test_media_download_uses_the_token_on_both_steps_and_returns_bytes():
    p, seen = _provider(_media_handler())
    got = p.download_media("MEDIA1", max_bytes=1024)
    assert got.data == b"\xff\xd8synthetic" and got.declared_type == "image/jpeg"
    assert [str(r.url) for r in seen] == [f"{BASE}/MEDIA1", "https://media.provider.invalid/file/1"]
    assert all(r.headers["Authorization"] == f"Bearer {TOKEN}" for r in seen)


def test_media_declared_too_large_is_refused_before_download():
    p, seen = _provider(_media_handler(info={"url": "https://media.provider.invalid/f", "file_size": 2048}))
    with pytest.raises(ProviderPermanentError, match="larger than the limit"):
        p.download_media("M", max_bytes=1024)
    assert len(seen) == 1  # the file itself was never fetched


def test_media_larger_than_declared_is_refused_after_download():
    p, _ = _provider(_media_handler(info={"url": "https://media.provider.invalid/f"}, data=b"x" * 2048))
    with pytest.raises(ProviderPermanentError, match="larger than the limit"):
        p.download_media("M", max_bytes=1024)


@pytest.mark.parametrize("info", [{}, {"mime_type": "image/jpeg"}])
def test_media_lookup_without_a_url_is_permanent(info):
    p, _ = _provider(_media_handler(info=info))
    with pytest.raises(ProviderPermanentError):
        p.download_media("M", max_bytes=1024)


def test_media_lookup_refused_is_permanent():
    p, _ = _provider(_media_handler(meta_status=404))
    with pytest.raises(ProviderPermanentError, match="media lookup failed"):
        p.download_media("M", max_bytes=1024)


def test_media_file_fetch_failure_is_retryable():
    p, _ = _provider(_media_handler(file_status=500))
    with pytest.raises(ProviderTransientError):
        p.download_media("M", max_bytes=1024)


@pytest.mark.parametrize("exc", [httpx.ConnectError("x"), httpx.ReadTimeout("x")])
def test_media_network_errors_are_retryable(exc):
    p, _ = _provider(_raise(exc))
    with pytest.raises(ProviderTransientError):
        p.download_media("M", max_bytes=1024)


# --- configuration, interface and webhook signature -------------------------------------


def test_build_provider_refuses_when_disabled_or_without_a_token():
    with pytest.raises(ProviderNotConfigured):
        build_provider(PHONE_ID, Settings(_env_file=None, messaging_provider="disabled"))  # type: ignore[call-arg]
    with pytest.raises(ProviderNotConfigured) as err:
        build_provider(PHONE_ID, Settings(_env_file=None, messaging_provider="meta"))  # type: ignore[call-arg]
    _no_secrets(err.value)


def test_build_provider_returns_the_real_adapter_with_configured_values_and_sends_nothing():
    cfg = Settings(_env_file=None, messaging_provider="meta", whatsapp_api_base=BASE, whatsapp_access_token=TOKEN)  # type: ignore[call-arg]
    p = build_provider(PHONE_ID, cfg)
    try:
        assert isinstance(p, MetaCloudProvider)
        assert p.base == BASE and p.phone_number_id == PHONE_ID
        assert p.headers == {"Authorization": f"Bearer {TOKEN}"}
    finally:
        p.client.close()


def _signature(fn: Callable[..., object]) -> list[tuple[str, inspect._ParameterKind]]:
    return [(p.name, p.kind) for p in inspect.signature(fn).parameters.values()]


@pytest.mark.parametrize("method", ["send_template", "send_text", "download_media"])
def test_real_and_fake_providers_match_the_production_protocol(method):
    """Second remediation: compare each method's parameter names, order and
    kinds with the MessagingProvider protocol the worker and inbound code are
    typed against, so the fake cannot drift from the real adapter unnoticed."""
    expected = _signature(getattr(MessagingProvider, method))
    assert _signature(getattr(MetaCloudProvider, method)) == expected
    assert _signature(getattr(FakeProvider, method)) == expected
    # The real adapter also keeps the protocol's return types.
    assert inspect.signature(getattr(MetaCloudProvider, method)).return_annotation == (
        inspect.signature(getattr(MessagingProvider, method)).return_annotation
    )


def test_both_providers_declare_a_name():
    real = MetaCloudProvider(BASE, PHONE_ID, TOKEN, client=httpx.Client(transport=httpx.MockTransport(_ok())))
    assert (real.name, FakeProvider().name) == ("meta", "fake")


_FAILURES: list[Callable[[httpx.Request], httpx.Response]] = [
    lambda _r: httpx.Response(429, json={"error": {"code": 4, "message": f"slow down {TOKEN}"}}),
    lambda _r: httpx.Response(500, text=f"upstream echoed Bearer {TOKEN} for {TO}"),
    lambda _r: httpx.Response(401, json={"error": {"code": 190, "message": f"Invalid token {TOKEN}"}}),
    lambda _r: httpx.Response(200, json={"messages": []}),
    _raise(httpx.ConnectError("refused")),
    _raise(httpx.ReadTimeout("read timeout")),
]


def test_token_never_appears_in_any_diagnostic_output(caplog):
    """Second remediation: the old check (`repr` of the object) could not
    fail. This one collects everything an operator would see when a send
    goes wrong (the adapter's repr/str, every raised error with its full
    traceback including chained httpx causes, and DEBUG logs from httpx and
    the app), while the provider's own error bodies echo the token back."""
    caplog.set_level(logging.DEBUG)
    seen: list[str] = []
    used_token = False
    for handler in _FAILURES:
        p, requests = _provider(handler)
        seen += [repr(p), str(p)]
        with pytest.raises(ProviderError) as err:
            p.send_text(TO, BODY_TEXT)
        seen.append("".join(traceback.format_exception(err.value)))
        used_token |= any(r.headers.get("Authorization") == f"Bearer {TOKEN}" for r in requests)
    for media_handler in (_media_handler(meta_status=401), _media_handler(file_status=500)):
        p, _ = _provider(media_handler)
        with pytest.raises(ProviderError) as err:
            p.download_media("MEDIA1", max_bytes=1024)
        seen.append("".join(traceback.format_exception(err.value)))
    seen.append(caplog.text)
    # The check is not vacuous: the secret really was in play on the wire.
    assert used_token
    everything = "\n".join(seen)
    assert TOKEN not in everything
    assert BODY_TEXT not in everything


def _sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_webhook_signature_verification():
    body = b'{"entry": []}'
    assert verify_signature("app-secret", body, _sign("app-secret", body))
    assert not verify_signature("app-secret", body, _sign("other-secret", body))
    assert not verify_signature("app-secret", body + b" ", _sign("app-secret", body))
    assert not verify_signature("app-secret", body, None)
    assert not verify_signature("app-secret", body, "")
    assert not verify_signature("app-secret", body, _sign("app-secret", body).replace("sha256=", "sha1="))
