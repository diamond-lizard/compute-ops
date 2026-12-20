"""The transport every vast.ai call is made through.

Depending on this abstraction rather than on one concrete HTTP library is what
lets the API client be built, in a test, with a transport that answers from a
script instead of from the network --- no rate limit to provoke, no server error
to wait for, and no money at risk.
"""

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class HttpTransport(Protocol):
    """Carries one request and returns the answer, or reports having none."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Carry out one request and return whatever answer arrived.

        Returns the response for any status, including 429 and 5xx. Raises
        NetworkFailureError when no answer arrived at all.
        """
        ...
