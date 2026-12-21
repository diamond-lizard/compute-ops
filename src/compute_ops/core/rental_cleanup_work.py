#!/usr/bin/env python3
# Recheck one original rental under its held lock and resume only its own work.
"""Adopt exact matches, keep proven readiness, then resume authorised cleanup."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_recovery_report as report
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.rental_cleanup_lookup import Cleaner, Findings, read_work, watch
from compute_ops.core.rental_repair_pin import PinRepair, Repair, repair_pin
from compute_ops.core.rental_resource_report import resources
from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.create_attempt_types import AttemptLookup
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.cleanup_origins import Origin
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.pin_files import Reader


def _unknown(work: Cleanup) -> tuple[tuple[ResourceKind, Origin], ...]:
    both = ((ResourceKind.INSTANCE, work.instance), (ResourceKind.VOLUME, work.volume))
    return tuple((k, o) for k, o in both if o is not None and o.identity is None)


def _recheck(c: Cleaner, kind: ResourceKind, origin: Origin) -> report.Seen:
    """Look the label up once; only a unique exact match is recorded as recovered."""
    found, outcome = Findings(), report.Rechecked.UNDECIDED
    try:
        watch(c, origin, found)
    except PinSlotError, ResourceConflictError:
        return report.Seen(kind, origin.label, outcome)
    if found.adopted:
        outcome = report.Rechecked.ADOPTED
    elif isinstance(found.seen, CompleteNegative):
        outcome = report.Rechecked.ABSENT
    return report.Seen(kind, origin.label, outcome)


def _completed(run: RentalRun, work: Cleanup) -> bool:
    if work.instance is None or work.instance.identity is None:
        return False
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        return readiness(db, work.instance.attempt_id).completed_at is not None


def _prime(run: RentalRun, work: Cleanup, reader: Reader) -> tuple[Repair, bool]:
    """Repair the pin locally, then finish proven readiness or begin cleanup."""
    origin = work.instance
    pin = repair_pin(run, origin.attempt_id, reader) if origin else report.NO_REPAIR
    if pin.outcome is PinRepair.REFUSED:
        return pin, False
    at = run.clock()
    with run.step(at) as db:
        recover_rental(db, run.proof, run.attempt.op_id, at)
    return pin, _completed(run, work)


def recover_one(
    run: RentalRun,
    lookup: AttemptLookup,
    resolved: Resolved,
    reader: Reader,
    sleep: Callable[[float], None],
) -> report.Handled:
    """Recheck, then finish or clean up one original rental under its own lock.

    Ordered cleanup owns the observation once cleanup is required; an
    unidentified creation never starts cleanup from a later negative lookup.
    """
    op_id, work = run.attempt.op_id, read_work(run)
    seen: tuple[report.Seen, ...] = ()
    if work.policy != "required":
        c = Cleaner(run, lookup, resolved, sleep)
        seen = tuple(_recheck(c, k, o) for k, o in _unknown(work))
        work = read_work(run)
    origin, pin, done = work.instance, report.NO_REPAIR, False
    known = not work.uncertain if origin is None else origin.identity is not None
    if work.policy == "eligible" and known:
        pin, done = _prime(run, work, reader)
    required = read_work(run).policy == "required"
    cleanup = cleanup_rental(run, lookup, resolved, sleep) if required else None
    end = read_work(run)
    late = cleanup is not None and cleanup.late is not None
    stuck = end.uncertain or pin.outcome is PinRepair.REFUSED or late
    live = end.policy in ("eligible", "required")
    held = cleanup.resources if cleanup else (() if done else resources(end))
    return report.Handled(op_id, seen, pin, done, cleanup, None, stuck, live, held)
