#!/usr/bin/env python3
# Run failed-rental cleanup against real state and a scripted port, with make pytest.
"""Real writer, operation and state; a restart reacquires the unfinished rental."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from attempt_support import FRESH, INSTANCE
from creation_support import started
from fake_access import reopened
from name_support import checked
from state_fixtures import viewed

from compute_ops.core.create_attempt_types import Unresolved
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_cleanup import cleanup_rental
from compute_ops.core.rental_run import RentalRun
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.operations import resume
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from collections.abc import Iterator

    from create_attempt_support import Lookup
    from destroy_resume_support import KindPort
    from state_fixtures import Bound

    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.state.rental import Rental


@contextmanager
def failed(bound: Bound, policy: Rental = FRESH) -> Iterator[RentalRun]:
    """Hold a rental whose instance create is unclear, with its volume if fresh."""
    with started(bound, policy) as run:
        if policy is FRESH:
            run.confirm("11")
            run.dispatch(INSTANCE, checked())
        run.unclear()
        yield run


def _release(run: RentalRun) -> None:
    """Release the operation lock unless the cleanup already ended it."""
    if run.owner.activity.current == run.attempt.op_id:
        run.finish()


@contextmanager
def resumed(bound: Bound) -> Iterator[RentalRun]:
    """Reacquire the unfinished rental under a new writer, with no armed grant."""
    access = reopened(bound)
    with viewed(bound.root) as db:
        sql = "SELECT attempt_id FROM attempt WHERE kind = 'instance'"
        attempt = read_attempt(db, db.execute(sql).fetchone()[0])
    with writer(bound.root) as owner:
        stamp = local_evidence(owner.root).observed
        resume(owner, Decision(stamp, bound.account, access.clock()), attempt.op_id)
        run = RentalRun(owner, bound.account, access.clock, attempt)
        try:
            yield run
        finally:
            _release(run)


def original(run: RentalRun, attempt_id: str | None = None) -> Unresolved:
    """Supply the complete-negative wait result of the run's own attempt."""
    return Unresolved(CompleteNegative(), attempt_id or run.attempt.attempt_id)


def drive(
    run: RentalRun,
    bound: Bound,
    lookup: Lookup,
    port: KindPort,
    wait: Unresolved | None = None,
) -> tuple[CleanupResult, list[float]]:
    """Run one cleanup pass and return its report with every pause taken."""
    naps: list[float] = []
    resolved = Resolved(port, bound.account)
    result = cleanup_rental(run, lookup, resolved, naps.append, original=wait)
    return result, naps


def tries(bound: Bound) -> list[tuple[str, str, str | None]]:
    """List every charged try as (kind, outcome, reply) in charge order."""
    with viewed(bound.root) as db:
        rows = db.execute(
            "SELECT d.kind, t.outcome, t.reason_code FROM delete_try t "
            "JOIN deletion d USING (delete_id) ORDER BY d.authorized_at, t.ordinal"
        )
        return [(kind, outcome, reason) for kind, outcome, reason in rows]
