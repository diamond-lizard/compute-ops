#!/usr/bin/env python3
# Decide what a destruction does when the account no longer lists its target.
"""A vanished target is only ever closed out, and only if that is what was shown."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import PresenceUnknownError
from compute_ops.core.destroy_binding import CHANGED
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target
    from compute_ops.core.destroy_preview import DestructionPreview


class TargetGoneError(Exception):
    """Raised when the account does not list the target to be destroyed.

    ``closed`` says its pending deletion was just closed without any send.
    """

    def __init__(self, target: Target, *, closed: bool = False) -> None:
        """Record what is missing and whether its deletion was closed."""
        self.target = target
        self.closed = closed
        super().__init__(f"{target.kind.value} {target.qualified} is not listed")


def known(target: Target, presence: Presence) -> TargetCheck:
    """Turn evidence into a check; inconclusive evidence stops everything."""
    if presence is Presence.UNKNOWN:
        raise PresenceUnknownError(target)
    return TargetCheck(target.identity, target.kind, presence)


def is_gone(target: Target, preview: DestructionPreview, check: TargetCheck) -> bool:
    """Return whether the target is gone, as the preview said it was.

    A target that vanished after it was shown as listed is refused, with the
    plain absence signal. One shown as gone that is listed again is refused
    as a change: nothing shown was agreed to for destroying it.
    """
    gone = check.presence is not Presence.LIVE
    if gone != preview.absent:
        raise TargetGoneError(target) if gone else StateError(CHANGED)
    return gone
