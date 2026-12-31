#!/usr/bin/env python3
# Verify a volume is attached and mounted from positive provider and guest evidence.
"""Missing evidence waits; a wrong volume, identity or another user stops at once."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.mount_poll import poll_to_deadline
from compute_ops.core.readiness_deadlines import timely
from compute_ops.core.readiness_terms import (
    AttachmentNotVerifiedError,
    AttachmentRejectedError,
)
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.volume_shared import VolumeSharedError
from compute_ops.providers.base.provider_inventory import VerificationLevel
from compute_ops.providers.base.provider_mount_identity import IdentityResult
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from compute_ops.core.readiness_deadlines import (
        Deadline,
        GuestLook,
        VolumeObserver,
    )
    from compute_ops.core.readiness_terms import MountTarget
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId

UNABLE = "The provider cannot verify the promised attachment level"
WRONG = "The guest mount is definitively not the requested volume"
OTHER = "The provider answered for a different volume"
ELSEWHERE = "The guest answered for a different mount path"


def _listed_alone(users: tuple[ResourceId, ...], target: MountTarget) -> bool:
    """Say whether the instance is listed; any other listed user is definitive."""
    if others := [user for user in users if user != target.instance]:
        raise VolumeSharedError(target.volume, others)
    return bool(users)


def look(
    provider: VolumeObserver,
    guest: GuestLook,
    target: MountTarget,
    deadline: Deadline,
) -> MountLevel | None:
    """Make one look; None means no positive evidence yet."""
    found = timely(deadline, lambda left: provider.find_volume(target.volume, left))
    if not isinstance(found, ExactMatch):
        return None
    info = found.value
    if info.ref != target.volume:
        raise AttachmentRejectedError(OTHER)
    level = provider.verification_level(info)
    exact = level is VerificationLevel.EXACT_IDENTITY
    floor = level is VerificationLevel.ATTACHMENT_AND_MOUNT
    if not exact and not (floor and target.required is MountLevel.ATTACHMENT):
        raise AttachmentRejectedError(UNABLE)
    attached = info.attached_instances
    if attached is None or not _listed_alone(attached, target):
        return None
    mount = timely(deadline, guest)
    if not isinstance(mount, ExactMatch):
        return None
    if mount.value.path.as_posix() != target.mount_path:
        raise AttachmentRejectedError(ELSEWHERE)
    if not exact:
        return MountLevel.ATTACHMENT
    same = timely(deadline, lambda _: provider.check_mount_identity(info, mount.value))
    if same is IdentityResult.MISMATCH:
        raise AttachmentRejectedError(WRONG)
    return MountLevel.EXACT if same is IdentityResult.MATCH else None


def verify_mount(
    provider: VolumeObserver,
    guest: GuestLook,
    target: MountTarget,
    waiting: Waiting,
    deadline: Deadline,
) -> MountLevel:
    """Poll within the stage's deadline, which began earlier, or say it failed."""
    bounded = replace(waiting, timeout_seconds=deadline.remaining())
    level = poll_to_deadline(
        lambda: look(provider, guest, target, deadline), bounded, lambda _: None
    )
    if level is None:
        raise AttachmentNotVerifiedError(target)
    return level
