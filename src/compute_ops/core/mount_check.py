"""Confirming a persistent volume is genuinely mounted, not merely attached.

A volume vast.ai has attached and a volume the instance can actually read and
write are not the same thing, so the instance itself is asked, inside the same
bounded window as waiting for it to answer at all.

Each look reads the guest's own table of mounts once. Exactly one well-formed
entry at exactly the requested path confirms the mount. Anything else leaves it
unconfirmed: no such entry, stacked entries, or a failed or malformed read.
Running out of time reports only that no mount could be confirmed.
"""

from typing import TYPE_CHECKING

from compute_ops.core.guest_mounts import GUEST_MOUNTS_COMMAND, observe_mount
from compute_ops.core.instance_names import qualified
from compute_ops.core.mount_poll import poll_to_deadline
from compute_ops.core.progress import waiting_progress
from compute_ops.providers.base.provider_observation import (
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from compute_ops.core.instance_access import Access
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import GuestMount
    from compute_ops.providers.base.provider_observation import LookupResult


class VolumeNotMountedError(Exception):
    """Raised when no mount at the path could be confirmed in the time allowed."""

    def __init__(self, instance: ResourceId, mount_path: str, seconds: float) -> None:
        """Record which instance, where the volume was expected, and for how long."""
        self.instance = instance
        self.mount_path = mount_path
        message = (
            f"could not confirm a mount at {mount_path} on instance "
            f"{qualified(instance)} within {seconds:.0f}s"
        )
        super().__init__(message)


def observe_guest_mount(access: Access, mount_path: str) -> LookupResult[GuestMount]:
    """Read the instance's mounts once: exact match, none, or inconclusive."""
    asked = access.transport.run(access.target, GUEST_MOUNTS_COMMAND)
    if asked.status != 0:
        return Inconclusive.FAILED_READ
    return observe_mount(asked.stdout, mount_path)


def wait_until_mounted(
    access: Access,
    mount_path: str,
    waiting: Waiting,
) -> GuestMount:
    """Wait until exactly one mount is at the path, or say plainly none was seen."""
    description = f"waiting for {mount_path} to be mounted"
    bound = waiting.timeout_seconds

    def probe() -> GuestMount | None:
        seen = observe_guest_mount(access, mount_path)
        return seen.value if isinstance(seen, ExactMatch) else None

    with waiting_progress(description, waiting.progress, bound) as bar:
        mount = poll_to_deadline(probe, waiting, bar)
    if mount is None:
        raise VolumeNotMountedError(access.instance, mount_path, bound)
    return mount
