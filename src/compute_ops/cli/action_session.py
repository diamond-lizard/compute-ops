#!/usr/bin/env python3
# Imported by provider-backed state commands, rental included, after parsing.
"""Compose one provider session from injected services; nothing opens early."""

import sys
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.api import LocalState, open_vast_session
from compute_ops.cli.local_maintenance_consent import ask_on_stderr
from compute_ops.cli.marketplace import live_host
from compute_ops.core.clock import utc_microseconds
from compute_ops.core.confirmation import Confirmation
from compute_ops.core.stderr_line import warn_on_stderr

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.api import Clock, RetryConfig, VastSession
    from compute_ops.cli.marketplace import Host
    from compute_ops.config.read_access import ReadAccess

type SessionOpener = Callable[
    [str, LocalState, RetryConfig], AbstractContextManager[VastSession]
]
"""Open a session for one API key, state area and read policy."""


@dataclass(frozen=True, slots=True)
class ActionHost:
    """Configuration and credentials, session, consent and clock."""

    market: Host
    open_session: SessionOpener
    confirmation: Confirmation
    now: Clock


def _ask_at_terminal(prompt: str) -> str:
    """Ask on stderr; raise EOFError unless standard input is a terminal."""
    if not sys.stdin.isatty():
        raise EOFError
    return ask_on_stderr(prompt)


def live_action_host() -> ActionHost:
    """Use this process, ``pass``, HTTPS and the terminal; perform no I/O yet."""
    return ActionHost(
        live_host(),
        open_vast_session,
        Confirmation(ask=_ask_at_terminal),
        utc_microseconds,
    )


def warn_unclosed(error: Exception) -> None:
    """Say that a session did not close; what was done in it stands."""
    name = type(error).__name__
    warn_on_stderr(f"Closing the provider session failed ({name}).")


@contextmanager
def opened_session(
    host: ActionHost, root: Path, access: ReadAccess
) -> Iterator[VastSession]:
    """Read the configured credential, then yield one session and close it."""
    key = host.market.services.read_key(access.pass_entry)
    local = LocalState(root, host.now)
    with host.open_session(key, local, access.retry) as session:
        yield session
