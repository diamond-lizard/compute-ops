#!/usr/bin/env python3
# Resume one interrupted deletion: verify under the writer, then spend what is left.
"""Only the original budget is spent; unknown evidence changes and sends nothing."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import PresenceUnknownError, RefusedError, Target
from compute_ops.core.destroy_gone import UnseenPendingError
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
from compute_ops.core.destroy_spend import BudgetSpentError, spend
from compute_ops.core.destroy_tries import Tries
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operations import resume
from compute_ops.core.state.resumable_deletes import belongs, ordering

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess


def look(resolved: Resolved, target: Target) -> Presence:
    """Read the whole inventory; an expected provider failure is unknown."""
    try:
        return resolved.port.observe(target, inventory=True)
    except resolved.refusals:
        return Presence.UNKNOWN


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


def resume_one(
    owner: WriterLock,
    access: StateAccess,
    resolved: Resolved,
    intent: Deletion,
    sleep: Callable[[float], None],
) -> Result:
    """Resume one deletion under the borrowed writer, releasing only its own lock."""
    target = Target(intent.identity, intent.kind)
    with installation(owner.root) as tree, snapshot(tree) as db:
        owned = belongs(db, resolved.proof, intent)
    presence = look(resolved, target) if owned else Presence.UNKNOWN
    if not owned or presence is Presence.UNKNOWN:
        status = Status.UNKNOWN if owned else Status.ACCOUNT
        why = "could not be read conclusively" if owned else "has another account"
        text = f"{what(target)} {why}; nothing changed; {BILLING}"
        return Result(target, status, text)
    held = ordering(owner.root, intent) if presence is Presence.LIVE else None
    if held is not None:
        text = f"{what(target)} waits: {held}"
        return Result(target, Status.BLOCKED, f"{text}; nothing changed; {BILLING}")
    check = TargetCheck(intent.identity, intent.kind, presence)
    port, proof = resolved.port, resolved.proof
    tries = Tries(port, access, owner, proof, target, intent.budget, sleep)
    local = (BudgetSpentError, PresenceUnknownError, RefusedError, UnseenPendingError)
    expected: tuple[type[Exception], ...] = (*local, *resolved.refusals)
    error: Exception | None = None
    try:
        resume(owner, tries.decision(), intent.op_id)
        spend(tries, intent, check, closing=False)
    except expected as raised:
        error = raised
    finally:
        tries.release(intent.op_id)
    if isinstance(error, UnseenPendingError):
        return Result(target, Status.UNSEEN, f"{what(target)}: {error}")
    return outcome(tries, intent, access.tool.command_name, error)
