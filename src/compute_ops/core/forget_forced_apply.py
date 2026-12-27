#!/usr/bin/env python3
# Imported by forced forgetting: check the answer again and discard, under the writer.
"""A problem the question did not show refuses, and nothing is changed."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import CHANGED
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.forget_forced_look import look
from compute_ops.core.forget_listing import sought
from compute_ops.core.key_sight import require_sight_kept
from compute_ops.core.state import operation_locks
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.forced_removal import cleaning_operation, discard
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.forget_forced_look import Look
    from compute_ops.core.forget_listing import Listing
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount

_NEW_PROBLEM = (
    "The instance listing changed for the worse since you answered; nothing was "
    "changed; run the command again"
)


def _commit(
    owner: WriterLock,
    proof: VerifiedAccount,
    now: Look,
    at: int,
    *,
    gone: bool,
) -> None:
    """Discard in one guarded write, holding the lock of the cleanup it ends."""
    records = now.records
    named = ResourceId(records.provider, records.named)
    check = TargetCheck(named, ResourceKind.INSTANCE, Presence.UNKNOWN)
    decision = Decision(now.observed, proof, at)
    with installation(owner.root, owner, exclusive=True) as tree, ExitStack() as files:
        with snapshot(tree) as db:
            audit = decision.resolution(db, check, Action.FORGET)
            cleaning = cleaning_operation(db, records)
        if cleaning is not None:
            operation_locks.acquire(files, tree, cleaning, new=False)
        with write(tree, decision, audit) as db:
            discard(db, records, now.effects, at, gone=gone)


def apply(  # noqa: PLR0913
    owner: WriterLock,
    access: StateAccess,
    port: Listing,
    proof: VerifiedAccount,
    *,
    shown: Look,
    before: frozenset[str] | None,
) -> Look:
    """Discard what was agreed to if it still stands, and return what went.

    The records, the deletions and the cleanup must be those shown; a revision
    which moved for something else does not matter.
    """
    records = shown.records
    named = ResourceId(records.provider, records.named)
    now = look(owner.root, proof, named, access.tool.command_name)
    same = now.observed.installation_id == shown.observed.installation_id
    facts = (now.records, now.effects, now.volume)
    if not same or facts != (records, shown.effects, shown.volume):
        raise StateError(CHANGED)
    require_sight_kept(ResourceKind.INSTANCE, asked=not shown.warning, proof=proof)
    after = sought(port, now)
    unreadable = after is None and before is not None
    if unreadable or (after or frozenset()) - (before or frozenset()):
        raise StateError(_NEW_PROBLEM)
    unshown = now.records.target is not None and now.records.target.unshown
    absent = before == after == frozenset()
    sure = proof.sees_every_instance and not (unshown or now.records.borrowed)
    gone = absent and sure
    _commit(owner, proof, now, access.clock(), gone=gone)
    for key in now.records.keys:
        item = ResourceId(records.provider, key.instance_id)
        dispose_pin(owner, proof, item, ResourceKind.INSTANCE, access.clock())
    return now
