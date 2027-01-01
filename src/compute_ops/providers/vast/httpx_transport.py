"""Send one HTTPS request without following redirects or replaying it."""

from contextlib import contextmanager
from math import isfinite
from typing import TYPE_CHECKING

import httpx

from compute_ops.providers.vast.http_types import (
    DEFAULT_TIMEOUT_SECONDS,
    HttpResponse,
    NetworkFailureError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.providers.vast.http_types import HttpRequest


class UnsupportedUrlError(ValueError):
    """The provider transport sends credentials only over HTTPS."""


class HttpxTransport:
    """Borrow one synchronous client; sending never takes ownership of it."""

    def __init__(self, client: httpx.Client) -> None:
        """Use the caller's client for the lifetime of this transport."""
        self._client = client

    def send(self, request: HttpRequest) -> HttpResponse:
        """Transfer status, headers and bytes without decoding provider payloads."""
        if httpx.URL(request.url).scheme != "https":
            message = "Refusing to send a provider request over a non-HTTPS URL"
            raise UnsupportedUrlError(message)
        seconds = request.timeout_seconds
        if not isfinite(seconds) or seconds <= 0:
            message = "A provider request needs a finite positive timeout"
            raise ValueError(message)
        try:
            response = self._client.request(
                request.method,
                request.url,
                headers=request.headers,
                content=request.body,
                timeout=httpx.Timeout(seconds),
                auth=None,
                follow_redirects=False,
            )
        except httpx.RequestError as error:
            # The text can carry request data: only a create's operator view takes it.
            raise NetworkFailureError(
                request.method, request.url, type(error).__name__, str(error)
            ) from None
        return HttpResponse(response.status_code, response.content, response.headers)


@contextmanager
def open_transport(
    backend: httpx.BaseTransport | None = None,
) -> Iterator[HttpxTransport]:
    """Own one client and its backend for the duration of a provider session."""
    if backend is None:
        backend = httpx.HTTPTransport(retries=0, trust_env=False)
    with httpx.Client(
        transport=backend,
        timeout=httpx.Timeout(DEFAULT_TIMEOUT_SECONDS),
        follow_redirects=False,
        trust_env=False,
    ) as client:
        yield HttpxTransport(client)
