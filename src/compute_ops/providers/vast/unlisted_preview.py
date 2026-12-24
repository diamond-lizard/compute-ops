#!/usr/bin/env python3
# Imported by the instance preview for an unseen instance that is not listed.
"""Only recorded facts can be shown; agreeing still sends the delete."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_preview import DestructionPreview

if TYPE_CHECKING:
    from compute_ops.core.preview_record import Recorded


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
