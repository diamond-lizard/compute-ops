#!/usr/bin/env python3
# Imported by the cleanup send: confirm an acknowledged instance by its listing.
"""Only a listing without it lets the rental's cleanup go on to the volume."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_cleanup_lookup as look
from compute_ops.core import rental_cleanup_send as out
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import Result, Status, destroy_command
from compute_ops.core.destroy_verify import unconfirmed
from compute_ops.core.listed_wait import listed_until_gone
from compute_ops.core.state import operation_effects as effects
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.unseen_instances import unseen_instance
from compute_ops.core.unseen_settled import note_shown, settle_saying

if TYPE_CHECKING:
    from compute_ops.core.state.deletion_types import DeleteBudget
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.operation_write import Decision
    from compute_ops.core.state.unseen_instances import UnseenInstance


def _unseen(c: look.Cleaner, target: Target) -> UnseenInstance | None:
    with installation(c.run.owner.root) as tree, snapshot(tree) as db:
        return unseen_instance(db, target.identity, target.kind)


def send(
    c: look.Cleaner,
    intent: Deletion,
    check: TargetCheck,
    choice: Decision,
    found: look.Findings,
) -> out.Turn:
    """Send one try, then confirm an acknowledged instance by its listing."""
    turn = out.send(c, intent, check, choice, found)
    if turn is not out.Turn.ACKNOWLEDGED:
        return turn
    # The state has moved, so the loop must read it again even if nothing is left.
    _confirm(c, Target(intent.identity, intent.kind), intent.budget, found)
    return out.Turn.AGAIN


def _confirm(
    c: look.Cleaner, target: Target, budget: DeleteBudget, found: look.Findings
) -> None:
    """Read the listing within the recorded budget; send nothing more.

    Absent: settle as deleted and keep the rental's lock for its volume. Else
    mark it stopped, which keeps the volume. An unseen one is read only where a
    listing without it could settle it: its record fits, and the keys which read
    and settle both see every instance. A read which shows it records that;
    still unseen and not absent, it is left pending for the report to name.
    """
    sighted = c.resolved.proof.sees_every_instance and c.run.proof.sees_every_instance
    if (hidden := _unseen(c, target)) and (hidden.misfit or not sighted):
        return

    def read() -> Presence:
        seen = out.presence(c, target, listed=True).presence
        if seen is Presence.LIVE and _unseen(c, target):
            note_shown(c.run.owner, c.run.proof, target.identity, c.run.clock())
        return seen

    shown = listed_until_gone(
        target,
        read,
        budget,
        c.sleep,
        c.run.progress,
        unseen_at_start=hidden is not None,
    )
    if shown.seen is Presence.ABSENT:
        gone = effects.Absence(TargetCheck(target.identity, target.kind, shown.seen))
        decision, progress = look.decide(c.run), c.run.progress
        settle_saying(c.run.owner, decision, gone, progress, continue_cleanup=True)
        return
    if _unseen(c, target):
        return
    live = shown.seen is Presence.LIVE
    status = Status.ACKNOWLEDGED if live else Status.UNKNOWN
    command = destroy_command(target, c.run.tool.command_name)
    text = unconfirmed(target, shown, command)
    found.stopped[target.kind] = Result(target, status, text)
