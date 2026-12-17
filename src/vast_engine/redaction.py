"""Keeping the vast.ai API key out of everything this project says.

The key travels in a request header on every single call, so any code that turns
a request or a response into text --- a retry notice, an error message, a
traceback, a status report --- is one edit away from writing the key into a log.
Redaction therefore happens here, at that one point of conversion, rather than
being remembered at each place text is produced.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

REDACTED = "[redacted]"
SENSITIVE_HEADERS = frozenset({"authorization", "cookie", "set-cookie", "x-api-key"})
MAX_DETAIL_CHARACTERS = 500


def redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Return headers with the value of every credential-bearing one removed."""
    return {
        name: REDACTED if name.lower() in SENSITIVE_HEADERS else value
        for name, value in headers.items()
    }


def redact_secret(text: str, secret: str) -> str:
    """Return text with every occurrence of a secret replaced.

    A blank secret is ignored rather than matched everywhere, which would
    otherwise turn every message into redaction markers.
    """
    if not secret.strip():
        return text
    return text.replace(secret, REDACTED)


def summarise(text: str, secret: str, limit: int = MAX_DETAIL_CHARACTERS) -> str:
    """Return a short, redacted extract of a response body, for a message.

    Long bodies are truncated because an error message is read by a person; the
    first few hundred characters carry vast.ai's own explanation, and the rest
    is rarely more than noise.
    """
    redacted = redact_secret(text.strip(), secret)
    if len(redacted) <= limit:
        return redacted
    return f"{redacted[:limit]}..."
