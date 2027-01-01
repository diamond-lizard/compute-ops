#!/usr/bin/env python3
# Imported by the create attempt: show the operator why a create was not a success.
"""Printed once the outcome is durable or recording it failed, before any wait."""

from contextlib import contextmanager, suppress
from typing import TYPE_CHECKING

from compute_ops.core.unidentified_reply import Unidentified
from compute_ops.providers.base.provider_failures import ProviderFailure

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator


def quiet(_text: str) -> None:
    """Show nothing: the default for a caller that has nowhere to print."""


@contextmanager
def recorded(say: Callable[[], None]) -> Iterator[None]:
    """Run the recording step, then ``say``; if it raises, say, then re-raise it.

    The reply is shown either way. An ``Exception`` from ``say`` in the failing
    case is dropped, but a Ctrl-C during that print can replace the recording's
    error, which then stays as its context.
    """
    try:
        yield
    except Exception:
        with suppress(Exception):
            say()
        raise
    say()


def show_reply(warn: Callable[[str], None], sent: object) -> None:
    """Print the provider's text for a failure or an unnamed ID, if it sent any.

    The text may hold a secret: the operator asked to see it whole. It goes to
    ``warn`` and nowhere else. An interrupt during ``warn`` passes on, so the
    caller must have recorded the outcome, or failed to, before it calls this.
    """
    if isinstance(sent, ProviderFailure | Unidentified) and sent.shown is not None:
        warn(sent.shown)
