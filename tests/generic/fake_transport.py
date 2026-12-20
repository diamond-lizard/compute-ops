"""A transport that answers from a script instead of from the network.

Preferred to a mock that merely records calls: this is a small working
implementation of the same interface, so a test exercises the real client
against real responses in a controlled order, with no network and no money at
risk.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.http_types import (
    HttpRequest,
    HttpResponse,
    NetworkFailureError,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

Answer = HttpResponse | NetworkFailureError


class ScriptedTransport:
    """Answers each request with the next answer it was given."""

    def __init__(self, answers: Sequence[Answer]) -> None:
        """Store the answers to give, in the order they will be given."""
        self.answers = list(answers)
        self.requests: list[HttpRequest] = []

    def send(self, request: HttpRequest) -> HttpResponse:
        """Record the request and give the next scripted answer."""
        self.requests.append(request)
        if not self.answers:
            message = "the scripted transport ran out of answers"
            raise AssertionError(message)
        answer = self.answers.pop(0)
        if isinstance(answer, NetworkFailureError):
            raise answer
        return answer


def ok(body: str = '{"success": true}') -> HttpResponse:
    """Return a successful answer carrying a JSON body."""
    return HttpResponse(200, body.encode())


def rate_limited() -> HttpResponse:
    """Return the answer vast.ai gives when asked to slow down."""
    return HttpResponse(429, b"API requests too frequent: endpoint threshold=4.5")


def server_error() -> HttpResponse:
    """Return an answer that vast.ai itself failed to produce properly."""
    return HttpResponse(502, b"<html>bad gateway</html>")


def refused(status: int, error: str, message: str) -> HttpResponse:
    """Return a refusal in the shape vast.ai most commonly uses."""
    body = f'{{"success": false, "error": "{error}", "msg": "{message}"}}'
    return HttpResponse(status, body.encode())


def lost_connection() -> NetworkFailureError:
    """Return the failure raised when a call is never answered at all."""
    return NetworkFailureError(
        "POST",
        "https://console.vast.ai/api/v0/bundles/",
        "connection reset by peer",
    )
