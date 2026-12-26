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
SHOWN = (
    "The provider lists this instance, which it had never shown, so nothing was "
    "sent or settled. Run the command again to be asked about deleting it"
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


def shown_again(preview: DestructionPreview, check: TargetCheck) -> bool:
    """Say whether a read showed a never shown instance which absence would close.

    Either its preview did, as listed, or this recheck of a preview which only
    offered to close it. A send records its own sighting when it is charged.
    """
    seen = preview.read
    if seen is None or not seen.unseen or not seen.absence_closes:
        return False
    if check.presence is Presence.LIVE:
        return preview.acknowledged
    return not (preview.absent or preview.unlisted)


def closes_acknowledged(
    preview: DestructionPreview, check: TargetCheck, proof: Sighted
) -> bool:
    """Say whether an acknowledged instance is now absent from its listing.

    One shown as absent which is listed again is refused: only a close was
    agreed to. So is settling it under a fresh ``proof`` whose key is not shown
    to see every instance, if the question carried no warning: one which showed
    it as listed, or was asked under a passing key.
    """
    seen = preview.read
    if preview.acknowledged and check.presence is Presence.LIVE:
        never = seen is not None and seen.unseen
        raise StateError(SHOWN if never else RELISTED)
    acknowledged = seen is not None and seen.absence_closes
    closing = acknowledged and check.presence is Presence.ABSENT
    if seen is not None and closing:
        unwarned = not preview.absent or seen.sees_every_instance
        require_sight_kept(seen.kind, asked=unwarned, proof=proof)
    return closing
