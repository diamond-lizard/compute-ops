#!/usr/bin/env python3
# Imported by cli_resource_action_support: settings and the scripted session.
"""A session over a scripted wire stands where the HTTPS session would be."""

from contextlib import contextmanager
from typing import TYPE_CHECKING, Never

from fake_client import scripted_client

from compute_ops.api import VastSession

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.api import LocalState, RetryConfig
    from compute_ops.cli.action_session import SessionOpener
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.http_transport import HttpTransport

SETTINGS: dict[str, object] = {
    "cleanup_destroy_attempts": 2,
    "cleanup_destroy_wait_seconds": 1,
    "lock_wait_seconds": 1,
}


def no_transport() -> Never:
    """Fail: the scripted session owns its transport."""
    message = "The session opener owns the transport"
    raise AssertionError(message)


def opening(wire: HttpTransport, verify: AccountVerifier) -> SessionOpener:
    """Return an opener whose sessions talk to ``wire``."""

    @contextmanager
    def session(
        key: str, local: LocalState, _retry: RetryConfig
    ) -> Iterator[VastSession]:
        client = scripted_client(wire, key)
        yield VastSession(client, verify, local)

    return session
