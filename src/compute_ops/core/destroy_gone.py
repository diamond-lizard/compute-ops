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
    from compute_ops.core.state.unseen_instances import UnseenInstance


class TargetGoneError(Exception):
    """Raised when the account does not list the target to be destroyed.

    ``closed`` says its pending deletion was just closed without any send.
    """

    def __init__(self, target: Target, *, closed: bool = False) -> None:
        """Record what is missing and whether its deletion was closed."""
        self.target = target
        self.closed = closed
        super().__init__(f"{target.kind.value} {target.qualified} is not listed")


class UnseenPendingError(Exception):
    """Raised when a delete leaves an instance the provider never showed pending."""

    def __init__(self, unseen: UnseenInstance, *, acknowledged: bool) -> None:
        """Say what was sent and what may still be billing."""
        self.unseen = unseen
        self.acknowledged = acknowledged
        sent = (
            "the delete was acknowledged"
            if acknowledged
            else "the deletion is not confirmed"
        )
        super().__init__(
            f"{sent}, but the provider has never shown {unseen}, so it stays "
            "pending: it may still exist and be billing, and no new rental is "
            "allowed until it is seen or deliberately forgotten. Check the "
            "provider's console"
        )


def known(target: Target, presence: Presence) -> TargetCheck:
    """Turn evidence into a check; inconclusive evidence stops everything."""
    if presence is Presence.UNKNOWN:
        raise PresenceUnknownError(target)
    return TargetCheck(target.identity, target.kind, presence)


def is_gone(target: Target, preview: DestructionPreview, check: TargetCheck) -> bool:
    """Return whether the target is gone, as the preview said it was.

    A target that vanished after it was shown as listed is refused, with the
    plain absence signal. One shown as gone that is listed again is refused
    as a change: nothing shown was agreed to for destroying it. An instance
    which is sent to although unlisted (never shown, or owed by a failed
    rental) is not gone here: unlisted, it is sent to only if shown that way.
    """
    gone = check.presence is not Presence.LIVE
    seen = preview.read
    if seen is not None and seen.sends_first:
        if preview.absent or (gone and not preview.unlisted):
            raise StateError(CHANGED)
        return False
    if gone != preview.absent:
        raise TargetGoneError(target) if gone else StateError(CHANGED)
    return gone
