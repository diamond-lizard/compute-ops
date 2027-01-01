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
from compute_ops.core.state.damaged_price import hourly_text
from compute_ops.core.unseen_texts import closing_acknowledged, sending
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.verified_account import key_warning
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
    stated = CLOSES_ACKNOWLEDGED if seen.acknowledged else CLOSES_PENDING
    if seen.unseen:  # Only an acknowledged delete leaves one never shown to close.
        stated = closing_acknowledged(seen.unseen[0])
    warning = key_warning(seen.kind, sees_every_instance=seen.sees_every_instance)
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail=f"{stated} {warning}".rstrip(),
        read=seen,
        absent=True,
        acknowledged=seen.acknowledged,
    )


def _owed(seen: Recorded) -> str:
    rate = "not recorded"
    if seen.quote is not None:
        rate = hourly_text(seen.hourly_rate, seen.quote.currency)
    return (
        "the provider does not currently show this instance, and the delete its "
        "failed rental owes has had no answer, so it may exist and be billing. "
        f"Recorded: accepted {rate}. Agreeing sends its delete before its "
        "absence is accepted"
    )


def unlisted(seen: Recorded, instance_vast_id: int) -> DestructionPreview:
    """Describe from its record an instance which is sent to although unlisted."""
    if seen.unseen:
        detail = sending(seen.unseen[0], sighted=seen.sees_every_instance)
    else:
        detail = _owed(seen)
    return DestructionPreview(
        what=f"instance {instance_vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail=detail,
        read=seen,
        unlisted=True,
    )
