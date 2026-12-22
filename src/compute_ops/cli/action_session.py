#!/usr/bin/env python3
# Imported by provider-backed state commands, rental included, after parsing.
"""Compose one provider session from injected services; nothing opens early."""

import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.api import LocalState, open_vast_session
from compute_ops.cli.local_maintenance_consent import ask_on_stderr
from compute_ops.cli.marketplace import live_host
from compute_ops.core.confirmation import Confirmation

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.api import Clock, OwnerProof, RetryConfig, VastSession
    from compute_ops.cli.marketplace import Host
    from compute_ops.config.read_access import ReadAccess

type SessionOpener = Callable[
    [str, OwnerProof, LocalState, RetryConfig], AbstractContextManager[VastSession]
]
"""Open a session for one API key, owner proof, state area and read policy."""


@dataclass(frozen=True, slots=True)
class ActionHost:
    """Configuration and credentials, owner proof, session, consent and clock."""

    market: Host
    prove: OwnerProof
    open_session: SessionOpener
    confirmation: Confirmation
    now: Clock


def _unproven(_api_key: str) -> None:
    """No inventory owner can be proven for Vast; a user ID is not proof."""


def _ask_at_terminal(prompt: str) -> str:
    """Ask on stderr; raise EOFError unless standard input is a terminal."""
    if not sys.stdin.isatty():
        raise EOFError
    return ask_on_stderr(prompt)


def _microseconds() -> int:
    """Return the current time in integer UTC microseconds."""
    return time.time_ns() // 1000


def live_action_host() -> ActionHost:
    """Use this process, ``pass``, HTTPS and the terminal; perform no I/O yet."""
    return ActionHost(
        live_host(),
        _unproven,
        open_vast_session,
        Confirmation(ask=_ask_at_terminal),
        _microseconds,
    )


@contextmanager
def opened_session(
    host: ActionHost, root: Path, access: ReadAccess
) -> Iterator[VastSession]:
    """Read the configured credential, then yield one session and close it."""
    key = host.market.services.read_key(access.pass_entry)
    local = LocalState(root, host.now)
    with host.open_session(key, host.prove, local, access.retry) as session:
        yield session
