"""The transport actually used against vast.ai, built on the standard library.

Nothing here is specific to vast.ai; it is only the concrete half of the
transport abstraction, kept separate so that everything above it can be
exercised without a network. The standard library is enough for what this
project asks of HTTP, so no third-party client is depended on.
"""

import urllib.error
import urllib.request
from http.client import HTTPException

from compute_ops.providers.vast.http_types import (
    HttpRequest,
    HttpResponse,
    NetworkFailureError,
)

REQUIRED_SCHEME = "https://"


class UnsupportedUrlError(ValueError):
    """Raised for any URL that is not https.

    The vast.ai API key travels in a header on every call, so a plain-http URL
    would put it on the wire in the clear.
    """

    def __init__(self, url: str) -> None:
        """Record the URL that was refused."""
        self.url = url
        message = f"refusing to call a non-https URL: {url}"
        super().__init__(message)


class UrllibTransport:
    """Carries requests with urllib, and reports a lost call as such."""

    def __init__(self, opener: urllib.request.OpenerDirector | None = None) -> None:
        """Store the opener to use, building an ordinary one when given none."""
        self._opener = opener if opener is not None else urllib.request.build_opener()

    def send(self, request: HttpRequest) -> HttpResponse:
        """Carry out one request through this transport's opener."""
        return send_through(self._opener, request)


def send_through(
    opener: urllib.request.OpenerDirector,
    request: HttpRequest,
) -> HttpResponse:
    """Carry one request, turning a lost call into NetworkFailureError.

    An unwelcome status is an answer and comes back as an ordinary response;
    only a call that was never answered is raised, because such a call may still
    have taken effect at the other end.
    """
    prepared = as_urllib_request(request)
    try:
        with opener.open(prepared, timeout=request.timeout_seconds) as reply:
            return HttpResponse(reply.status, decode(reply.read()), dict(reply.headers))
    except urllib.error.HTTPError as error:
        return HttpResponse(error.code, decode(error.read()), dict(error.headers))
    except (HTTPException, OSError) as error:
        raise NetworkFailureError(request.method, request.url, str(error)) from error


def as_urllib_request(request: HttpRequest) -> urllib.request.Request:
    """Convert a request into urllib's own type, refusing anything but https."""
    if not request.url.startswith(REQUIRED_SCHEME):
        raise UnsupportedUrlError(request.url)
    return urllib.request.Request(  # noqa: S310 -- the scheme is checked above
        request.url,
        data=request.body,
        headers=dict(request.headers),
        method=request.method,
    )


def decode(body: bytes) -> str:
    """Return a response body as text, never failing on unexpected bytes.

    An error body is often plain text of unknown encoding, and losing the
    explanation to a decoding error would be worse than a replacement
    character in it.
    """
    return body.decode("utf-8", errors="replace")
