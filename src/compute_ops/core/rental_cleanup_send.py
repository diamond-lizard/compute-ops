#!/usr/bin/env python3
# Read one target's presence and send its single charged deletion request.
"""A charged send is settled from its reply alone; a lost reply stays in flight."""

from enum import Enum
from typing import TYPE_CHECKING

from compute_ops.core import rental_cleanup_lookup as look
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import BILLING, Result, Status, what
from compute_ops.core.state import operation_effects as effects
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.volume_instance import kept_for
from compute_ops.core.volume_shared import spare
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.operation_write import Decision


class Turn(Enum):
    """Whether the cleanup loop should read its state again or stop."""

    AGAIN = "again"
    STOP = "stop"
    ACKNOWLEDGED = "acknowledged"


def presence(c: look.Cleaner, target: Target, *, listed: bool = False) -> TargetCheck:
    """Read the target; absence counts only from a complete listing of its kind."""
    port = c.resolved.port
    try:
        seen = port.observe(target, inventory=listed)
        if seen is Presence.ABSENT and not listed:
            seen = port.observe(target, inventory=True)
    except c.resolved.refusals:
        seen = Presence.UNKNOWN
    return TargetCheck(target.identity, target.kind, seen)


def halt(found: look.Findings, target: Target, status: Status, why: str) -> Turn:
    """Record why this target was left alone, and stop the cleanup loop."""
    text = f"{what(target)} {why}; {BILLING}"
    found.stopped[target.kind] = Result(target, status, text)
    return Turn.STOP


def held(c: look.Cleaner, target: Target, found: look.Findings) -> Turn | None:
    """Stop on a fresh volume which may be in use; record one another instance uses.

    Every cleanup delete passes here first, so the record of a shared volume
    precedes even the instance delete.
    """
    root, port = c.run.owner.root, c.resolved.port
    if why := kept_for(root, port, target, unsettled_only=False):
        return halt(found, target, Status.BLOCKED, f"was kept, nothing sent: {why}")
    moved = spare(c, look.read_work(c.run), found, target.kind)
    return Turn.AGAIN if moved else None


def send(
    c: look.Cleaner,
    intent: Deletion,
    check: TargetCheck,
    choice: Decision,
    found: look.Findings,
) -> Turn:
    """Charge at the checked stamp, send once and settle the reply from it alone.

    A not-found reply counts only with this run's own complete listing; a
    listing attached by the port is never evidence. A refusal stops, in-use
    goes on within the recorded budget, and a lost reply stays in flight. An
    acknowledged instance delete is returned for its listing to confirm.
    """
    run, target = c.run, Target(intent.identity, intent.kind)
    if (kept := held(c, target, found)) is not None:
        return kept
    spent = debit(run.owner, choice, intent, check)
    found.retry = intent.kind
    try:
        sent = c.resolved.port.send(target)
    except c.resolved.refusals:
        return Turn.AGAIN
    listing = None
    if sent.reply is Reply.NOT_FOUND:
        listing = presence(c, target, listed=True)
    receipt = effects.Receipt(spent, DeleteReport(sent.reply, listing))
    settle(run.owner, look.decide(run), receipt)
    if sent.reply is Reply.REFUSED:
        return halt(found, target, Status.REFUSED, "was refused deletion")
    if sent.reply is Reply.DELETED:
        found.retry = None
        if intent.kind is ResourceKind.INSTANCE:
            return Turn.ACKNOWLEDGED
    return Turn.AGAIN
