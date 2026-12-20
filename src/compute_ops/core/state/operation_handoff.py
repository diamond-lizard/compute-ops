#!/usr/bin/env python3
# Protect deletion settlement and any reactivated rental with the correct locks.
"""No reader may observe a continuation between publishing and taking its lock."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state import operation_locks
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_tries import charge_try
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_effects import Affected, Effect, affected, apply
from compute_ops.core.state.operation_ids import Coverage
from compute_ops.core.state.operation_links import additional, cleanup_pending
from compute_ops.core.state.operation_state import check_stamp, unfinished
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.recovery_progress import Action
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.delete_evidence import Debit
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.locks import WriterLock


def debit(
    owner: WriterLock,
    decision: Decision,
    intent: Deletion,
    check: TargetCheck,
) -> Debit:
    """Only an executing owner can commit a charge, never a stale operation ID."""
    owner.activity.require_current(intent.op_id)
    with installation(owner.root, owner) as tree:
        with snapshot(tree) as db:
            audit = decision.resolution(db, check, Action.CHARGE)
        with write(tree, decision, audit) as db:
            scope = Coverage(db, frozenset({intent.op_id}), owner.activity.approval)
            return charge_try(scope, decision.proof, intent, check, decision.at)


def settle(
    owner: WriterLock,
    decision: Decision,
    effect: Effect,
    *,
    continue_cleanup: bool = False,
) -> None:
    """Publish both effects atomically, retaining only a real continuation."""
    current = owner.activity.current
    with installation(owner.root, owner, exclusive=True) as tree, ExitStack() as files:
        with snapshot(tree) as db:
            check_stamp(db, decision.expected)
            work = affected(db, effect)
            audit = decision.resolution(db, work.target, work.action)
        extra = additional(current, work)
        if extra is not None:
            operation_locks.acquire(files, tree, extra, new=False)
        held = frozenset(key for key in (current, extra) if key is not None)
        with write(tree, decision, audit) as db:
            _record(Coverage(db, held), decision, effect, work)
            running = current is not None and unfinished(db, current, decision.proof)
            handoff = (
                continue_cleanup and extra is not None and cleanup_pending(db, extra)
            )
        if handoff and extra is not None and not running:
            owner.activity.retain(extra, files)
        elif not running:
            owner.activity.release()


def _record(
    scope: Coverage,
    decision: Decision,
    effect: Effect,
    work: Affected,
) -> None:
    if affected(scope.db, effect) != work:
        message = "Changed operation links; recheck before settlement"
        raise StateError(message)
    if work.linked is not None:
        scope.require(work.linked)
    apply(scope, decision, effect)
