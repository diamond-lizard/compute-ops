#!/usr/bin/env python3
# Read a cleanup target and its pending deletion before a try is spent.
"""A read either stops or settles the turn without a send, or yields its evidence."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_cleanup_lookup as look
from compute_ops.core import rental_cleanup_send as out
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state import operation_effects as effects
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.deletions import pending_for
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.send_first import sends_first

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Target
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.deletions import Deletion

type Read = tuple[TargetCheck, Deletion | None]


def read(
    c: look.Cleaner, work: Cleanup, target: Target, found: look.Findings
) -> Read | out.Turn:
    """Read the target and its pending deletion, or stop or settle without a send.

    An unlisted instance or volume is settled only after a delete for it was
    answered or its tries are spent, and an instance never while it is unseen;
    until then it is returned to be sent to.
    """
    check = out.presence(c, target)
    if check.presence is Presence.UNKNOWN:
        return out.halt(found, target, Status.UNKNOWN, "could not be read; unsent")
    with installation(c.run.owner.root) as tree, snapshot(tree) as db:
        intent = pending_for(db, check)
        owed = sends_first(db, target.identity, target.kind)
    if intent is not None and intent.op_id != work.op_id:
        return out.halt(found, target, Status.BLOCKED, "has another pending deletion")
    if check.presence is Presence.ABSENT and not owed:
        gone: effects.Effect = effects.Absence(check)
        if intent is not None:
            gone = effects.Recheck(intent.delete_id, check)
        return record(c, gone)
    return check, intent


def record(c: look.Cleaner, effect: effects.Effect) -> out.Turn:
    """Commit a settlement that sent nothing, then read the cleanup state again."""
    settle(c.run.owner, look.decide(c.run), effect)
    return out.Turn.AGAIN
