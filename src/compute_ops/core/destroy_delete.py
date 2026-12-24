#!/usr/bin/env python3
# Imported by the guarded destruction once the agreed target has been rechecked.
"""The operation lock opened for the deletion is released however spending ends."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_recovery import start
from compute_ops.core.destroy_spend import spend

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.destroy_tries import Tries
    from compute_ops.core.state.deletion_types import TargetCheck


def delete(
    tries: Tries,
    check: TargetCheck,
    preview: DestructionPreview,
    confirmation: Confirmation,
) -> None:
    """Open or continue the deletion and spend it under its own operation lock."""
    intent, check = start(tries, check, preview.recovery, confirmation)
    try:
        spend(tries, intent, check, closing=preview.absent)
    finally:
        tries.release(intent.op_id)
