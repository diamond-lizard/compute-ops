#!/usr/bin/env python3
# Turn an operator's request and accepted settings into the durable rental policy.
"""Fresh, existing or no attachment, decided by the same plan the operator saw."""

from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.core.state.rental import Attachment, Rental
from compute_ops.core.volume_action import VolumeMeansError
from compute_ops.core.volume_plan import VolumeIntent, VolumePlan, creates_volume
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.providers.vast.rent_terms import RentalSettings


def policy_for(
    plan: VolumePlan,
    mount_path: str | None,
    settings: RentalSettings,
    provider: str,
    prefix: str,
) -> Rental:
    """Return the durable policy: fresh, existing or no attachment at all."""
    attachment = None
    if plan.intent is not VolumeIntent.DO_NOT_CREATE_VOLUME:
        if mount_path is None:
            raise VolumeMeansError(plan.intent, "was given nowhere to mount a volume")
        existing = existing_volume(plan, provider)
        attachment = Attachment(
            mount_path, settings.mount_level, settings.mount_timeout_s, existing
        )
    return Rental(
        prefix=prefix,
        create_limit=settings.create_limit,
        cleanup_limit=settings.cleanup_limit,
        cleanup_wait_s=settings.cleanup_wait_s,
        readiness_timeout_s=settings.readiness_timeout_s,
        attachment=attachment,
    )


def existing_volume(plan: VolumePlan, provider: str) -> ResourceId | None:
    """Return the volume a reusing intent names; creating intents name none."""
    if creates_volume(plan.intent):
        return None
    if plan.existing_volume_id is None:
        raise VolumeMeansError(plan.intent, "names no volume to reuse")
    return ResourceId(provider, native_text(plan.existing_volume_id))
