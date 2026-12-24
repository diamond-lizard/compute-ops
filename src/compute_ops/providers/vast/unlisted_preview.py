#!/usr/bin/env python3
# Imported by the instance preview when one instance read shows nothing.
"""Only recorded facts can be shown for an instance which is not listed."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import PresenceUnknownError, Target
from compute_ops.core.destroy_preview import (
    CLOSES_ACKNOWLEDGED,
    CLOSES_PENDING,
    UNCLAIMED,
    DestructionPreview,
)
from compute_ops.core.native_ids import native_text
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.forget_absence import listed_record
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from compute_ops.core.preview_record import Recorded
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


def listed(client: VastClient, instance_vast_id: int) -> Record | None:
    """Read the complete listing; unreadable is unknown, never absent."""
    try:
        return listed_record(client, instance_vast_id)
    except VastApiError as error:
        identity = ResourceId("vast", native_text(instance_vast_id))
        target = Target(identity, ResourceKind.INSTANCE)
        raise PresenceUnknownError(target) from error


def closing(seen: Recorded, instance_vast_id: int) -> DestructionPreview:
    """Offer to close a pending or acknowledged deletion, sending nothing."""
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail=CLOSES_ACKNOWLEDGED if seen.acknowledged else CLOSES_PENDING,
        read=seen,
        absent=True,
        acknowledged=seen.acknowledged,
    )


def unlisted(seen: Recorded, instance_vast_id: int) -> DestructionPreview:
    """Describe an unseen instance from its record."""
    item = seen.unseen[0]
    volume = "none"
    if item.volume is not None:
        volume = f"volume {item.volume.provider}:{item.volume.native_id}, kept"
    detail = (
        "the provider does not currently show this instance and has never shown "
        "it, so it may exist and be billing. Recorded: accepted "
        f"{item.hourly_rate} {item.currency}/hour; linked volume: {volume}. "
        "Agreeing sends its delete; it stays pending afterwards"
    )
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=item.label,
        detail=detail,
        read=seen,
        unlisted=True,
    )
