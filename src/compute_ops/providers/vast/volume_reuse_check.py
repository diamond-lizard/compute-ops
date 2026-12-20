#!/usr/bin/env python3
# Confirm a volume a rental names for reuse is the root's own and on the offer.
"""Nothing is recorded or sent until the named volume proves reusable here."""

from typing import TYPE_CHECKING

from compute_ops.core.volume_plan import VolumeIntent
from compute_ops.providers.vast.volume_reuse import existing_volumes

if TYPE_CHECKING:
    from compute_ops.core.state_access import StateAccess
    from compute_ops.core.volume_plan import VolumePlan
    from compute_ops.providers.vast.vast_client import VastClient


class VolumeNotReusableError(Exception):
    """Raised when the volume a rental names is not usable on the offer."""

    def __init__(self, volume_id: int, machine_id: int) -> None:
        """Record which volume was named and the machine it would attach on."""
        self.volume_id = volume_id
        message = (
            f"volume {volume_id} cannot be attached on machine {machine_id}: "
            f"this root does not record it as a free volume that vast.ai "
            f"holds on that machine. Nothing has been rented"
        )
        super().__init__(message)


def require_reusable_here(
    client: VastClient,
    access: StateAccess,
    plan: VolumePlan,
    machine_id: int,
) -> None:
    """Refuse a reuse of a volume that is not this root's, live and on the machine.

    Only the reuse intent is checked; every other intent names no volume to
    attach. The check runs after consent and before anything is recorded.
    """
    if plan.intent is not VolumeIntent.REUSE or plan.existing_volume_id is None:
        return
    wanted = plan.existing_volume_id
    for volume in existing_volumes(client, access):
        if volume.volume_id == wanted and volume.machine_id == machine_id:
            return
    raise VolumeNotReusableError(wanted, machine_id)
