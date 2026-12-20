"""Confirming a persistent volume is genuinely mounted, not merely attached.

A volume vast.ai has attached and a volume the instance can actually read and
write are not the same thing, and everything the cache is for depends on the
second. So the instance itself is asked, inside the same bounded window as
waiting for it to answer at all, and nothing relies on the volume's contents
until it has said yes.

The kernel's own list of mounts is what is consulted, rather than looking for a
file: an empty directory where a volume should be looks exactly like a volume
that failed to mount.
"""

import shlex
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.pacing import Pacer
from compute_ops.core.progress import Advance, waiting_progress

if TYPE_CHECKING:
    from compute_ops.core.instance_access import Access
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId


class VolumeNotMountedError(Exception):
    """Raised when a volume never appeared as a mount within the time allowed."""

    def __init__(self, instance: ResourceId, mount_path: str, seconds: float) -> None:
        """Record which instance, where the volume was expected, and for how long."""
        self.instance = instance
        self.mount_path = mount_path
        message = (
            f"nothing is mounted at {mount_path} on instance {qualified(instance)} "
            f"after {seconds:.0f}s; the instance is left running, and nothing "
            f"has been written to that path"
        )
        super().__init__(message)


def mount_check_command(mount_path: str) -> str:
    """Return the command that asks an instance whether a volume is mounted."""
    quoted = shlex.quote(mount_path)
    surrounded = shlex.quote(f" {mount_path} ")
    return f"test -d {quoted} && grep -Fq {surrounded} /proc/mounts"


def is_mounted(access: Access, mount_path: str) -> bool:
    """Return whether the instance itself reports the volume as mounted."""
    asked = access.transport.run(access.target, mount_check_command(mount_path))
    return asked.status == 0


def wait_until_mounted(access: Access, mount_path: str, waiting: Waiting) -> None:
    """Wait until the volume is mounted, or say plainly that it never was."""
    description = f"waiting for {mount_path} to be mounted"
    bound = waiting.timeout_seconds
    with waiting_progress(description, waiting.progress, bound) as bar:
        mounted = poll_for_mount(access, mount_path, waiting, bar)
    if not mounted:
        raise VolumeNotMountedError(access.instance, mount_path, bound)


def poll_for_mount(
    access: Access,
    mount_path: str,
    waiting: Waiting,
    advance: Advance,
) -> bool:
    """Look for the mount until it appears, or until the time allowed runs out."""
    pacer = Pacer(waiting.interval_seconds, waiting.sleep, waiting.clock)
    started = waiting.clock()
    while waiting.clock() - started < waiting.timeout_seconds:
        pacer.wait()
        if is_mounted(access, mount_path):
            return True
        advance(waiting.interval_seconds)
    return False
