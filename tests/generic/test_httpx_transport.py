"""Exercise the injected HTTP client without reaching a socket."""

import httpx
import pytest
from fake_client import API_KEY, scripted_client

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.http_types import HttpRequest
from compute_ops.providers.vast.httpx_transport import (
    HttpxTransport,
    UnsupportedUrlError,
    open_transport,
)
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_errors import ApiStatusError


class ClosingBackend(httpx.MockTransport):
    """Record whether the owner closed the actual backend."""

    closed = False

    def close(self) -> None:
        """Observe the close initiated by the owned HTTP client."""
        self.closed = True
        super().close()


def test_owned_scope_preserves_bytes_and_closes_backend() -> None:
    backend = ClosingBackend(lambda _: httpx.Response(200, content=b"\xffraw"))
    with open_transport(backend) as transport:
        assert (
            transport.send(HttpRequest("GET", "https://provider.invalid/path")).body
            == b"\xffraw"
        )
        assert not backend.closed
    assert backend.closed


def test_owned_scope_also_closes_when_a_request_is_refused() -> None:
    def no_dispatch(_: httpx.Request) -> httpx.Response:
        pytest.fail("a non-HTTPS request was dispatched")

    backend = ClosingBackend(no_dispatch)
    with pytest.raises(UnsupportedUrlError), open_transport(backend) as transport:
        transport.send(HttpRequest("GET", "http://provider.invalid/path"))
    assert backend.closed


def test_redirect_never_sends_to_the_location_or_closes_borrowed_client() -> None:
    requests: list[httpx.Request] = []

    def redirect(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(307, headers={"Location": "https://elsewhere.invalid/"})

    with httpx.Client(
        transport=httpx.MockTransport(redirect), follow_redirects=True
    ) as borrowed:
        client = scripted_client(HttpxTransport(borrowed))
        call = ApiCall(
            CallKind.CREATE, "PUT", "/path", "create", payload={"label": "sample"}
        )
        with pytest.raises(ApiStatusError) as error:
            client.perform(call)
        assert error.value.status == 307
        assert not borrowed.is_closed
    (sent,) = requests
    assert sent.url.host == "console.vast.ai"
    assert sent.headers["Authorization"] == f"Bearer {API_KEY}"
    assert sent.content == b'{"label": "sample"}'
    assert sent.extensions["timeout"] == dict.fromkeys(
        ("connect", "read", "write", "pool"), 30.0
    )


@pytest.mark.parametrize("kind", [CallKind.CREATE, CallKind.DESTROY])
def test_lost_mutating_reply_is_uncertain_and_never_resent(kind: CallKind) -> None:
    seen: list[httpx.Request] = []

    def lost(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        raise httpx.ReadError(API_KEY, request=request)

    call = ApiCall(
        kind, "PUT" if kind is CallKind.CREATE else "DELETE", "/path", "change"
    )
    with (
        open_transport(httpx.MockTransport(lost)) as transport,
        pytest.raises(AmbiguousOutcomeError) as error,
    ):
        scripted_client(transport).perform(call)
    assert API_KEY not in str(error.value)
    assert len(seen) == 1
