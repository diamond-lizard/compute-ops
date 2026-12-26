#!/usr/bin/env python3
# Imported by the guarded destruction: read the agreed target again under the writer.
"""Only the provider's answer may differ here; local changes were refused before."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_gone import known
from compute_ops.core.key_sight import require_sight_kept
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Observer, Target
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.providers.base.verified_account import Sighted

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


def closes_acknowledged(
    preview: DestructionPreview, check: TargetCheck, proof: Sighted
) -> bool:
    """Say whether an acknowledged, seen instance is now absent from its listing.

    One shown as absent which is listed again is refused: only a close was
    agreed to. So is settling it under a fresh ``proof`` whose key is not shown
    to see every instance, if the question carried no warning: one which showed
    it as listed, or was asked under a passing key.
    """
    if preview.acknowledged and check.presence is Presence.LIVE:
        raise StateError(RELISTED)
    seen = preview.read
    acknowledged = seen is not None and seen.acknowledged and not seen.unseen
    closing = acknowledged and check.presence is Presence.ABSENT
    if seen is not None and closing:
        unwarned = not preview.absent or seen.sees_every_instance
        require_sight_kept(seen.kind, asked=unwarned, proof=proof)
    return closing
