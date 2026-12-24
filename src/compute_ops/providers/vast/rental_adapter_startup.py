#!/usr/bin/env python3
# Wait inside one budget for an exact Vast instance to say where it is reached.
"""Only an exact record still lacking host or port is pending; all else ends now."""

from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import checked_host, checked_port
from compute_ops.core.pacing import remaining_delay
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.providers.base.provider_inventory import VerificationLevel
from compute_ops.providers.base.provider_mount_identity import IdentityResult
from compute_ops.providers.base.provider_observation import Inconclusive
from compute_ops.providers.vast.checked_target import exact_record, literal_target

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import GuestMount, VolumeInfo
    from compute_ops.providers.base.ssh_target import SshTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


class Unproven:
    """Volume and guest evidence this adapter cannot give: always inconclusive."""

    def find_volume(self, _ref: ResourceId, _timeout: float) -> Inconclusive:
        """Read nothing."""
        return Inconclusive.FAILED_READ

    def verification_level(self, _volume: VolumeInfo) -> VerificationLevel:
        """Support no level."""
        return VerificationLevel.UNSUPPORTED

    def check_mount_identity(self, _v: VolumeInfo, _m: GuestMount) -> IdentityResult:
        """Prove nothing."""
        return IdentityResult.INCONCLUSIVE

    def observe(self, *_seen: object) -> Inconclusive:
        """Observe nothing."""
        return Inconclusive.FAILED_READ


def pending_target(
    client: VastClient,
    key: Path,
    instance: ResourceId,
    proof: VerifiedAccount,
    seen: Callable[[], None],
) -> SshTarget | None:
    """Return the endpoint, or None while the exact record has no host or port.

    The record must be this instance's, read for the proven account; ``seen`` is
    called once it is. A field that is present must be a literal, as
    ``fresh_target`` requires (a text port is refused); any other flaw is refused.
    """
    record = exact_record(client, instance, proof)
    seen()
    host, port = record.get("ssh_host"), record.get("ssh_port")
    if host is not None and port is not None:
        return literal_target(key, instance, record)
    if host is not None:
        checked_host(host)
    if port is not None:
        checked_port(port)
    return None


def wait_for_target(
    look: Callable[[], SshTarget | None], instance: ResourceId, waiting: Waiting
) -> SshTarget:
    """Look, pace and look again until an endpoint shows or the budget is spent.

    No look starts at or after the deadline and a reply that lands after it is
    discarded, so a late endpoint is never returned.
    """
    deadline = Deadline(waiting.timeout_seconds, waiting.clock)
    last: float | None = None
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
