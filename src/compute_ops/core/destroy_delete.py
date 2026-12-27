#!/usr/bin/env python3
# Imported by the guarded destruction once the agreed target has been rechecked.
"""The operation lock opened for the deletion is released however spending ends."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.destroy_damage import explaining
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.destroy_recovery import start
from compute_ops.core.destroy_spend import spend
from compute_ops.core.state.operation_effects import Absence
from compute_ops.core.unseen_settled import settle_saying
from compute_ops.core.volume_instance import require_free

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.destroy_tries import Tries
    from compute_ops.core.state.deletion_types import TargetCheck


def carry_out(
    tries: Tries,
    check: TargetCheck,
    preview: DestructionPreview,
    confirmation: Confirmation,
    *,
    closing: bool,
) -> bool:
    """Close the pending deletion, or delete, then finish the pin disposal.

    A damaged record which stops either is named, with what was sent. Return
    whether nothing was sent for an instance which is now taken as deleted.
    """
    owner, target = tries.owner, tries.target
    with explaining(owner.root, tries.port, target) as port:
        tries = replace(tries, port=port)
        if closing:
            settle_saying(owner, tries.decision(), Absence(check), None)
        else:
            require_free(owner.root, port, target, unsettled_only=True)
            closing = delete(tries, check, preview, confirmation)
        at = tries.access.clock()
        dispose_pin(owner, tries.proof, target.identity, target.kind, at)
    return closing


def delete(
    tries: Tries,
    check: TargetCheck,
    preview: DestructionPreview,
    confirmation: Confirmation,
) -> bool:
    """Open or continue the deletion and spend it under its own operation lock.

    Return what ``spend`` says.
    """
    intent, check = start(tries, check, preview.recovery, confirmation)
    try:
        return spend(tries, intent, check)
    finally:
        tries.release(intent.op_id)
