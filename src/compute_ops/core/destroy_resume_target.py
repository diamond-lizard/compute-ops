#!/usr/bin/env python3
# Resume one interrupted deletion: verify under the writer, then spend what is left.
"""Only the original budget is spent; unknown evidence changes and sends nothing."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import PresenceUnknownError, RefusedError, Target
from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_resume_outcome import outcome
from compute_ops.core.destroy_resume_results import BILLING, Result, Status, what
from compute_ops.core.destroy_spend import BudgetSpentError, spend
from compute_ops.core.destroy_tries import Tries
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operations import resume
from compute_ops.core.state.resumable_deletes import belongs, ordering
from compute_ops.core.state.send_first import absence_settles
from compute_ops.core.volume_instance import VolumeKeptError

if TYPE_CHECKING:
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.listed_wait import Pace
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess


def look(resolved: Resolved, target: Target) -> Presence:
    """Read the whole inventory; an expected provider failure is unknown."""
    try:
        return resolved.port.observe(target, inventory=True)
    except resolved.refusals:
        return Presence.UNKNOWN


def resume_one(
    owner: WriterLock,
    access: StateAccess,
    resolved: Resolved,
    intent: Deletion,
    pace: Pace,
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
    sends = presence is Presence.LIVE or not absence_settles(
        owner.root,
        target.identity,
        target.kind,
        sighted=resolved.proof.sees_every_instance,
    )
    held = ordering(owner.root, intent) if sends else None
    if held is not None:
        text = f"{what(target)} waits: {held}"
        return Result(target, Status.BLOCKED, f"{text}; nothing changed; {BILLING}")
    check = TargetCheck(intent.identity, intent.kind, presence)
    port, proof = resolved.port, resolved.proof
    budget = intent.budget
    tries = Tries(
        port,
        access,
        owner,
        proof,
        target,
        budget,
        pace.sleep,
        pace.progress,
        resumed=True,
    )
    pending = (UnseenPendingError, AcknowledgedError)
    held_back = (VolumeKeptError, *pending)
    local = (BudgetSpentError, PresenceUnknownError, RefusedError, *held_back)
    expected: tuple[type[Exception], ...] = (*local, *resolved.refusals)
    error: Exception | None = None
    try:
        resume(owner, tries.decision(), intent.op_id)
        spend(tries, intent, check)
    except expected as raised:
        error = raised
    finally:
        tries.release(intent.op_id)
    if isinstance(error, VolumeKeptError):
        return Result(target, Status.BLOCKED, f"{error}; {BILLING}")
    if isinstance(error, AcknowledgedError):
        return Result(target, error.status, str(error))
    if isinstance(error, UnseenPendingError):
        return Result(target, Status.UNSEEN, f"{what(target)}: {error}")
    return outcome(tries, intent, access.tool.command_name, error)
