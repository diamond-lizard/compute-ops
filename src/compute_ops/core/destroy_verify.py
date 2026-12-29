#!/usr/bin/env python3
# Imported after an acknowledged instance delete: only a listing can settle it.
"""Read the complete listing within the recorded budget; never send again."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_resume_results import Status, destroy_command, what
from compute_ops.core.listed_wait import listed_until_gone
from compute_ops.core.state.deletion_types import (
    DeleteOutcome,
    Presence,
    TargetCheck,
)
from compute_ops.core.state.operation_effects import Absence, Recheck
from compute_ops.core.unseen_settled import note_shown, settle_saying

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target
    from compute_ops.core.destroy_tries import Tries
    from compute_ops.core.listed_wait import Listed
    from compute_ops.core.state.deletions import Deletion


def unconfirmed(target: Target, found: Listed, command: str) -> str:
    """Say what an acknowledged but unconfirmed delete leaves, and what to run."""
    state = "it is still listed and may be billing"
    if found.seen is not Presence.LIVE:
        state = (
            "no complete listing could be read afterwards, so its existence is "
            "unknown; it may still exist and be billing"
        )
    elif not found.latest:
        state = (
            "it was still listed when the listing could last be read; later reads "
            "failed, so it may still exist and be billing"
        )
    return (
        f"the deletion of {what(target)} was acknowledged, but {state}. No further "
        f"delete is sent automatically; to send a new one, run '{command}'"
    )


class AcknowledgedError(Exception):
    """Raised when an acknowledged instance is not yet shown to be gone."""

    def __init__(self, target: Target, found: Listed, command_name: str) -> None:
        """Keep what the listings said; ``status`` sums it up."""
        self.target = target
        self.presence = found.seen
        live = found.seen is Presence.LIVE
        self.status = Status.ACKNOWLEDGED if live else Status.UNKNOWN
        command = destroy_command(target, command_name)
        super().__init__(unconfirmed(target, found, command))


def close_vanished(tries: Tries, intent: Deletion, check: TargetCheck) -> bool:
    """Settle a target found absent; say whether as deleted, not merely gone."""
    effect = Recheck(intent.delete_id, check)
    settle_saying(tries.owner, tries.decision(), effect, tries.progress)
    return tries.fresh(intent.delete_id).outcome is DeleteOutcome.DELETED


def confirm_gone(tries: Tries, intent: Deletion) -> None:
    """Settle an acknowledged instance as deleted once a listing omits it.

    A read which shows a never shown one records that. Still never shown and
    not found absent, it stays pending, as ``UnseenPendingError`` says.
    """
    target = tries.target

    def read() -> Presence:
        seen = tries.port.observe(target, inventory=True)
        if seen is Presence.LIVE and tries.unseen():
            at = tries.access.clock()
            note_shown(tries.owner, tries.proof, target.identity, at)
        return seen

    found = listed_until_gone(
        target,
        read,
        intent.budget,
        tries.sleep,
        tries.progress,
        unseen_at_start=tries.unseen() is not None,
    )
    if found.seen is not Presence.ABSENT:
        if hidden := tries.unseen():
            raise UnseenPendingError(hidden, acknowledged=True)
        raise AcknowledgedError(target, found, tries.access.tool.command_name)
    gone = TargetCheck(target.identity, target.kind, found.seen)
    settle_saying(tries.owner, tries.decision(), Absence(gone), tries.progress)
