#!/usr/bin/env python3
# Imported by the rental adapter: read a seen instance's endpoint again.
"""A missed read ends this only for an instance a complete listing omits too."""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.checked_target import literal_target
from compute_ops.providers.vast.classified_reads import classified
from compute_ops.providers.vast.instance_states import reported_state, status_message
from compute_ops.providers.vast.reported_terms import reported_terms
from compute_ops.providers.vast.startup_record import startup_record
from compute_ops.providers.vast.startup_wait import wait_for_target

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.reported_terms import Report
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


def _unsaid(_state: str, _message: str) -> None:
    """Tell nobody."""


def seen_target(  # noqa: PLR0913
    client: VastClient,
    key: Path,
    instance: ResourceId,
    prove: Callable[[], VerifiedAccount],
    waiting: Waiting,
    *,
    report: Report,
    shown: Callable[[str, str], None] = _unsaid,
) -> SshTarget:
    """Return the endpoint of an instance already seen, reading again if missed.

    ``shown`` gets the state and message of a record before its endpoint is read
    from it.
    """

    def read() -> SshTarget | None:
        record = startup_record(client, instance, prove(), sighted=True)
        if record is None:
            return None
        report(reported_terms(record))
        shown(reported_state(record), status_message(record))
        return literal_target(key, instance, record)

    def look() -> SshTarget | None:
        return classified(read)

    found = look()
    if found is not None:
        return found
    return wait_for_target(look, instance, waiting, waiting.clock())
