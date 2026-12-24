#!/usr/bin/env python3
# Imported by the rental adapter: startup reads that may not show the instance.
"""A missed read ends a wait only for a seen instance a listing omits too."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number
from compute_ops.core.pacing import remaining_delay
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.vast.checked_target import exact_record, literal_target
from compute_ops.providers.vast.classified_reads import classified
from compute_ops.providers.vast.forget_absence import instance_inventory
from compute_ops.providers.vast.instance_states import InstanceAbsentError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def startup_record(
    client: VastClient, instance: ResourceId, proof: VerifiedAccount, *, sighted: bool
) -> Record | None:
    """Return the instance's record, or None while it is merely not visible.

    An instance already ``sighted`` is gone only if a complete listing omits it
    too, and then ``InstanceAbsentError`` is raised. One never seen is not
    visible yet, whatever the reads say.
    """
    try:
        return exact_record(client, instance, proof)
    except InstanceAbsentError:
        number = native_number(instance.native_id)
        if sighted and instance_inventory(client, number) is Presence.ABSENT:
            raise
        return None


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


def seen_target(
    client: VastClient,
    key: Path,
    instance: ResourceId,
    prove: Callable[[], VerifiedAccount],
    waiting: Waiting,
) -> SshTarget:
    """Return the endpoint of an instance already seen, reading again if missed."""

    def read() -> SshTarget | None:
        record = startup_record(client, instance, prove(), sighted=True)
        return None if record is None else literal_target(key, instance, record)

    def look() -> SshTarget | None:
        return classified(read)

    found = look()
    if found is not None:
        return found
    return wait_for_target(look, instance, waiting, waiting.clock())
