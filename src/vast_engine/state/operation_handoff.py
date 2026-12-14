#!/usr/bin/env python3
# Protect deletion settlement and any reactivated rental with the correct locks.
"""No reader may observe a continuation between publishing and taking its lock."""

import sqlite3
from contextlib import ExitStack

from vast_engine.state import operation_locks
from vast_engine.state.database import snapshot
from vast_engine.state.delete_evidence import Debit
from vast_engine.state.delete_tries import charge_try
from vast_engine.state.deletion_types import TargetCheck
from vast_engine.state.deletions import Deletion
from vast_engine.state.installation import installation
from vast_engine.state.locks import WriterLock
from vast_engine.state.operation_effects import Affected, Effect, affected, apply
from vast_engine.state.operation_ids import Coverage
from vast_engine.state.operation_state import check_stamp, unfinished
from vast_engine.state.operation_write import Decision, write
from vast_engine.state.recovery_progress import Action
from vast_engine.state.schema import StateError


def debit(
    owner: WriterLock,
    decision: Decision,
    intent: Deletion,
    check: TargetCheck,
) -> Debit:
    """Only an executing owner can commit a charge, never a stale operation ID."""
    held = owner.activity.current
    if held != intent.op_id:
        message = "Deletion requires its own execution lock"
        raise StateError(message)
    with installation(owner.root, owner) as tree:
        with snapshot(tree.path) as db:
            audit = decision.resolution(db, check, Action.CHARGE)
        with write(tree, decision, audit) as db:
            scope = Coverage(db, frozenset({intent.op_id}))
            return charge_try(scope, decision.proof, intent, check, decision.at)


def _additional(current: str | None, work: Affected) -> str | None:
    same_rental = work.primary is None and work.linked == current
    if work.primary != current and not same_rental:
        message = "Result does not belong to the executing operation"
        raise StateError(message)
    return work.linked if work.linked != current else None


def _cleanup(db: sqlite3.Connection, linked: str | None) -> bool:
    row = db.execute(
        "SELECT 1 FROM operation WHERE op_id = ? AND disposition = 'unresolved' "
        "AND stage IN ('cleanup_instance','cleanup_volume') AND ended_at IS NULL",
        (linked,),
    ).fetchone()
    return row is not None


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
        with snapshot(tree.path) as db:
            check_stamp(db, decision.expected)
            work = affected(db, effect)
            audit = decision.resolution(db, work.target, work.action)
        extra = _additional(current, work)
        if extra is not None:
            operation_locks.acquire(files, tree, extra, new=False)
        held = frozenset(key for key in (current, extra) if key is not None)
        with write(tree, decision, audit) as db:
            _record(Coverage(db, held), decision, effect, work)
            running = current is not None and unfinished(db, current, decision.proof)
            handoff = continue_cleanup and extra is not None and _cleanup(db, extra)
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
