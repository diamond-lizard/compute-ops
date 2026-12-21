#!/usr/bin/env python3
# Choose the next failed-rental target and spend at most one try on it.
"""Each volume try follows a fresh complete label negative taken at its own stamp."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core import rental_cleanup_lookup as look
from compute_ops.core import rental_cleanup_send as out
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state import operation_effects as effects
from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import NegativeLookup, Presence, TargetCheck
from compute_ops.core.state.deletions import pending_for
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_steps import step
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.operation_write import Decision

type Bound = tuple[TargetCheck, Decision]


def _bound(
    c: look.Cleaner, work: Cleanup, check: TargetCheck, found: look.Findings
) -> Bound | out.Turn:
    """Bind a try to the stamp read before its label lookup; a late match goes first."""
    before = look.decide(c.run)
    origin = look.unidentified(work)
    if origin is None or check.kind is not ResourceKind.VOLUME:
        return check, before
    if look.watch(c, origin, found):
        found.retry = None
        return out.Turn.AGAIN
    if not isinstance(found.seen, CompleteNegative):
        target = Target(check.identity, check.kind)
        return out.halt(found, target, Status.UNKNOWN, "waits for a readable label")
    if look.decide(c.run).expected != before.expected:
        message = "Local state changed during the label lookup"
        raise StateError(message)
    negative = NegativeLookup(origin.attempt_id, origin.label, before.expected)
    return replace(check, negative=negative), before


def _try(
    c: look.Cleaner,
    work: Cleanup,
    check: TargetCheck,
    intent: Deletion | None,
    found: look.Findings,
) -> out.Turn:
    """Open the instruction, reconcile an interrupted try or send the next one."""
    bound = _bound(c, work, check, found)
    if isinstance(bound, out.Turn):
        return bound
    check, choice = bound
    if intent is None:
        with step(c.run.owner, choice, work.op_id) as db:
            authorize_cleanup(db, c.run.proof, work.op_id, check, choice.at)
        return out.Turn.AGAIN
    if intent.in_flight:
        return out.record(c, effects.Recheck(intent.delete_id, check))
    return out.send(c, intent, check, choice, found)


def attempt(c: look.Cleaner, work: Cleanup, found: look.Findings) -> out.Turn:
    """Spend at most one try on the next target in cleanup order, or stop."""
    kind = work.first
    origin = work.instance if kind is ResourceKind.INSTANCE else work.volume
    if kind is None or kind in found.stopped or origin is None:
        return out.Turn.STOP
    if origin.identity is None or origin.exhausted:
        return out.Turn.STOP
    target = Target(origin.identity, kind)
    if found.retry is kind:
        c.sleep(work.budget.wait_s)
    check = out.presence(c, target)
    if check.presence is Presence.UNKNOWN:
        return out.halt(found, target, Status.UNKNOWN, "could not be read; unsent")
    with installation(c.run.owner.root) as tree, snapshot(tree) as db:
        intent = pending_for(db, check)
    if intent is not None and intent.op_id != work.op_id:
        return out.halt(found, target, Status.BLOCKED, "has another pending deletion")
    if check.presence is Presence.ABSENT:
        gone: effects.Effect = effects.Absence(check)
        if intent is not None:
            gone = effects.Recheck(intent.delete_id, check)
        return out.record(c, gone)
    return _try(c, work, check, intent, found)
