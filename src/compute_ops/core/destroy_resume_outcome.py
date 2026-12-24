#!/usr/bin/env python3
# Imported by the deletion resume: word what the ledger says after one target.
"""Read the recorded outcome afresh; nothing here sends or settles."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume_results import (
    BILLING,
    Result,
    Status,
    destroy_command,
    forget_command,
    refused_since,
    stalled,
    what,
)
from compute_ops.core.state.deletion_types import DeleteOutcome

if TYPE_CHECKING:
    from compute_ops.core.destroy_tries import Tries
    from compute_ops.core.state.deletions import Deletion


def outcome(
    tries: Tries, intent: Deletion, command: str, error: Exception | None
) -> Result:
    """Read what the ledger now says and report it exactly."""
    target, now = tries.target, tries.fresh(intent.delete_id)
    if now.outcome is DeleteOutcome.DELETED:
        return Result(target, Status.DELETED, f"{what(target)} was deleted")
    if now.outcome is DeleteOutcome.GONE:
        text = f"{what(target)} is no longer on the account; its record is kept"
        forget = forget_command(target, command)
        return Result(target, Status.GONE, f"{text}. Discard it with '{forget}'")
    if now.outcome is DeleteOutcome.EXHAUSTED:
        text = f"no deletion tries remain for {what(target)}; {BILLING}"
        again = destroy_command(target, command)
        return Result(target, Status.EXHAUSTED, f"{text}. Check, then '{again}'")
    refused = refused_since(tries.owner.root, intent.delete_id, intent.spent)
    return stalled(target, now.remaining, error, refused=refused)
