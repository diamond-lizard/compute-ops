#!/usr/bin/env python3
# Recheck earlier rentals and released labels under the writer a later rent holds.
"""Borrow the caller's writer; no new rental, create, reconnect or mount."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_recovery_report as report
from compute_ops.core.rental_cleanup_work import recover_one
from compute_ops.core.rental_recovery_ports import late_arrivals, trusted
from compute_ops.core.rental_run import RentalRun
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_state import rental_work
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.operations import resume
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.stopped_work import noting, rental_stopped

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_recovery_ports import Adapter, Ports
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess

_ATTEMPT = (
    "SELECT attempt_id FROM attempt WHERE op_id = ? "
    "ORDER BY status = 'abandoned', kind <> 'instance', created_at DESC"
)


def _current(root: Path, op_id: str) -> Attempt | None:
    """Read the rental's newest attempt, or None once it is no longer ours."""
    with installation(root) as tree, snapshot(tree) as db:
        if not rental_work(db, op_id):
            return None
        row = db.execute(_ATTEMPT, (op_id,)).fetchone()
        if row is None:
            message = "Selected rental has no attempt record; inspect local state"
            raise StateError(message)
        return read_attempt(db, row[0])


def _attend(
    owner: WriterLock,
    access: StateAccess,
    adapter: Adapter | None,
    ports: Ports,
    op_id: str,
) -> report.Handled:
    """Take one rental's lock, recheck it under the writer, release what is held.

    Without a trusted provider, or once settled or released, it is skipped; one no
    longer normal, current, unfinished work under the lock is never looked up.
    """
    if adapter is None:
        return report.Handled(op_id, skipped="no verified provider", unresolved=True)
    proof, gone = adapter.resolved.proof, report.Handled(op_id, skipped="not current")
    if (attempt := _current(owner.root, op_id)) is None:
        return gone
    decision = Decision(local_evidence(owner.root).observed, proof, access.clock())
    resume(owner, decision, op_id)
    run = RentalRun(owner, proof, access.clock, attempt, access.tool, ports.progress)
    try:
        if _current(owner.root, op_id) is None:
            return gone
        resolved = adapter.resolved
        return recover_one(run, adapter.lookup, resolved, ports.reader, ports.sleep)
    finally:
        if owner.activity.current == op_id:
            run.finish()


def recover_rentals(
    owner: WriterLock, access: StateAccess, ports: Ports
) -> report.Recovery:
    """Recheck every original rental, then report released labels now present.

    Each provider is resolved once, now, and must match the stored account
    before any lookup; otherwise its rentals are skipped and left unresolved.
    A pending restoration recovery selects nothing and is reported.
    """
    owner.require_root(access.root)
    owner.activity.require_idle()
    with installation(owner.root) as tree, snapshot(tree) as db:
        order, restoring = rental_work(db), pending_recovery(db) is not None
    adapters: dict[str, Adapter | None] = {}
    handled: list[report.Handled] = []
    with noting(lambda: rental_stopped(owner.root, access.tool, order, handled)):
        for name in dict.fromkeys(provider for _, provider in order):
            adapters[name] = trusted(owner.root, ports, name)
        for op_id, provider in order:
            handled.append(_attend(owner, access, adapters[provider], ports, op_id))
        late, unchecked = late_arrivals(owner.root, adapters, ports)
    return report.Recovery(tuple(handled), late, unchecked, restoring)
