"""The operator's view of what vast.ai answered to a create that did not succeed.

Shown with nothing removed or shortened, because the operator must see it to judge
what happened; invalid UTF-8 is replaced and an empty body is shown as ``(empty)``.
It can hold a secret. It is printed and never stored.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_errors import VastApiError


def showing[E: VastApiError](error: E, shown: str) -> E:
    """Give a failed call's classification the text the operator may see."""
    error.provider_failure = replace(error.provider_failure, shown=shown)
    return error


def shown_reply(status: int, body: bytes) -> str:
    """Give the status and the whole body, undecoded beyond UTF-8 replacement."""
    text = body.decode("utf-8", errors="replace") or "(empty)"
    return f"vast.ai answered HTTP {status}; its whole reply follows:\n{text}"


def shown_unread(reason: str, text: str) -> str:
    """Say that no complete reply could be read, with the exception's type and text.

    The transport cannot tell a reply that never came from one that broke off or
    could not be decoded, so the words claim neither.
    """
    return f"no complete reply from vast.ai could be read: {reason}: {text}"
