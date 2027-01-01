"""What a request to vast.ai looks like, and what comes back from one.

These are deliberately plain: a method, a URL, headers, an optional body, and a
status with the bytes that came with it. Nothing here knows what vast.ai's API
means, only how to carry one call to it and one answer back, so that a test can
construct either by hand without a network.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

DEFAULT_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class HttpRequest:
    """One request, fully described, ready for any transport to carry.

    The timeout bounds a single attempt, not the whole operation: giving up on
    one silent connection is what lets the retry mechanism try another.
    """

    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS


@dataclass(frozen=True)
class HttpResponse:
    """One answer that genuinely arrived, whatever its status.

    A 429 or a 500 is still an answer and is returned rather than raised: which
    of those is worth retrying, and for which kind of call, is a decision made
    elsewhere, and a transport that raised on them would have taken it already.
    """

    status: int
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)


class NetworkFailureError(Exception):
    """Raised when a request produced no answer at all.

    A dropped connection, a refused connection, a name that would not resolve,
    or a timeout. Distinct from an unwelcome status, because a call that was
    never answered may still have taken effect on vast.ai's side.
    """

    def __init__(self, method: str, url: str, reason: str, text: str = "") -> None:
        """Record which call failed and what the transport reported.

        ``reason`` is the exception's type; ``text`` is its own words, for an
        operator's eyes only.
        """
        self.method = method
        self.url = url
        self.reason = reason
        self.text = text
        message = f"{method} {url} failed without a reply: {reason}"
        super().__init__(message)
