#!/usr/bin/env python3
# Imported by the rental adapter: startup reads that may not show the instance.
"""A missed read ends a wait only for a seen instance a listing omits too."""

from typing import TYPE_CHECKING

from compute_ops.core.pacing import remaining_delay
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.providers.vast.checked_target import literal_target
from compute_ops.providers.vast.classified_reads import classified
from compute_ops.providers.vast.reported_terms import reported_terms
from compute_ops.providers.vast.startup_record import startup_record

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.reported_terms import Report
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


def wait_for_target(
    look: Callable[[], SshTarget | None],
    instance: ResourceId,
    waiting: Waiting,
    last: float | None = None,
) -> SshTarget:
    """Look, pace and look again until an endpoint shows or the budget is spent.

    No look starts at or after the deadline and a reply that lands after it is
    discarded, so a late endpoint is never returned. ``last`` is when a look was
    already made, so that the first one here is paced after it.
    """
    deadline = Deadline(waiting.timeout_seconds, waiting.clock)
    while True:
        pause = remaining_delay(last, waiting.clock(), waiting.interval_seconds)
        pause = min(pause, deadline.remaining())
        if pause > 0:
            waiting.sleep(pause)
        if deadline.expired():
            break
        last = waiting.clock()
        found = look()
        if found is not None and not deadline.expired():
            return found
        if deadline.expired():
            break
    detail = "the provider reported no endpoint before the deadline"
    raise InstanceNeverReadyError(instance, waiting.timeout_seconds, detail)


def seen_target(  # noqa: PLR0913
    client: VastClient,
    key: Path,
    instance: ResourceId,
    prove: Callable[[], VerifiedAccount],
    waiting: Waiting,
    *,
    report: Report,
) -> SshTarget:
    """Return the endpoint of an instance already seen, reading again if missed."""

    def read() -> SshTarget | None:
        record = startup_record(client, instance, prove(), sighted=True)
        if record is None:
            return None
        report(reported_terms(record))
        return literal_target(key, instance, record)

    def look() -> SshTarget | None:
        return classified(read)

    found = look()
    if found is not None:
        return found
    return wait_for_target(look, instance, waiting, waiting.clock())
