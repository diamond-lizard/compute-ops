#!/usr/bin/env python3
# Imported by the guarded destruction: read the agreed target again under the writer.
"""Only the provider's answer may differ here; local changes were refused before."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_gone import known
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Observer, Target
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state.deletion_types import TargetCheck

RELISTED = (
    "The provider lists this instance again, so nothing was sent or recorded. "
    "Run the command again to be asked about deleting it"
)


def looked(
    port: Observer, target: Target, preview: DestructionPreview, *, unsure: bool
) -> TargetCheck:
    """Read the target as its preview did.

    ``unsure`` says one missing read settles nothing here, for an unseen
    instance or an acknowledged delete: the complete listing then decides.
    """
    check = known(target, port.observe(target, inventory=preview.absent))
    if unsure and not preview.absent and check.presence is Presence.ABSENT:
        return known(target, port.observe(target, inventory=True))
    return check


def closes_acknowledged(preview: DestructionPreview, check: TargetCheck) -> bool:
    """Say whether an acknowledged, seen instance is now absent from its listing.

    One shown as absent which is listed again is refused: only a close was
    agreed to.
    """
    if preview.acknowledged and check.presence is Presence.LIVE:
        raise StateError(RELISTED)
    seen = preview.read
    acknowledged = seen is not None and seen.acknowledged and not seen.unseen
    return acknowledged and check.presence is Presence.ABSENT
