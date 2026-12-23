#!/usr/bin/env python3
# Clean up a failed rental in order: its instance first, then its own fresh volume.
"""Runs under the held operation lock; never replays a create, consent or budget."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_cleanup_lookup as look
from compute_ops.core import rental_cleanup_send as out
from compute_ops.core.destroy_disposal import dispose_pin
from compute_ops.core.rental_cleanup_begin import begin, covers, hold, recover
from compute_ops.core.rental_cleanup_report import CleanupResult, summarize
from compute_ops.core.rental_cleanup_target import attempt
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.original_observation import AttemptLookup
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.cleanup_state import Cleanup


def _sweep(c: look.Cleaner, found: look.Findings) -> Cleanup:
    """Clean up in order, then look once more; a late match goes first."""
    while True:
        while attempt(c, work := look.read_work(c.run), found) is out.Turn.AGAIN:
            pass
        origin = look.unidentified(work)
        if origin is None:
            return work
        if not look.watch(c, origin, found, commit=hold(c, work.op_id)):
            return work


def _ready(run: RentalRun, work: Cleanup) -> bool:
    """Read whether durable evidence already proves every readiness check."""
    instance = work.instance
    if instance is None or instance.identity is None:
        return False
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        return readiness(db, instance.attempt_id).ready


def _admit(run: RentalRun, resolved: Resolved, work: Cleanup) -> None:
    """Check the operation, grant, mode and account before any provider I/O."""
    proof, held = run.proof, resolved.proof
    if (proof.provider, proof.account_id) != (held.provider, held.account_id):
        message = "The provider port is not for this rental's verified account"
        raise StateError(message)
    run.owner.activity.require_current(work.op_id)
    run.grant.revoke()
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        require_normal(db)
        verify_account(db, proof)
    if work.provider != proof.provider:
        message = "The rental belongs to another provider"
        raise StateError(message)


def cleanup_rental(
    run: RentalRun,
    lookup: AttemptLookup,
    resolved: Resolved,
    sleep: Callable[[float], None],
    *,
    original: Unresolved | None = None,
) -> CleanupResult:
    """Settle readiness or clean up a failed rental, instance before volume.

    ``original`` is the run's own wait result. Only a complete negative for the
    exact unresolved attempt lets cleanup begin for an unknown instance; a
    later recovery omits it and so keeps the linked volume. Needs the operation
    lock, which stays held, or is retaken only to read the label last.
    """
    work = look.read_work(run)
    _admit(run, resolved, work)
    covered = covers(run, work, original)
    c, found = look.Cleaner(run, lookup, resolved, sleep), look.Findings()
    ready = _ready(run, work)
    if ready:
        recover(run, work.op_id)
        work = look.read_work(run)
    elif begin(c, work, found, covered=covered):
        work = _sweep(c, found)
    gone = work.instance
    if gone is not None and gone.gone and gone.identity is not None:
        dispose_pin(
            run.owner, run.proof, gone.identity, ResourceKind.INSTANCE, run.clock()
        )
    return summarize(c, work, found, ready=ready, covered=covered)
