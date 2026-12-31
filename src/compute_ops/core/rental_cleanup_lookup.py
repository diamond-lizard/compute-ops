#!/usr/bin/env python3
# Share cleanup state reads, label lookups and late-match binding for rentals.
"""A label lookup is a provider read; only an exact match is recorded, as recovered."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.rental_cleanup_stamp import observed
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.creation_result import CreationResult
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.resources import Observation, Provenance, Target
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.unsaved_create import saving
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.destroy_resume_results import Resolved, Result
    from compute_ops.core.original_observation import AttemptLookup, Undecided
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.cleanup_origins import Origin
    from compute_ops.core.state.cleanup_state import Cleanup
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import CompleteNegative


@dataclass(frozen=True, slots=True)
class Cleaner:
    """The held run and the injected lookup, provider port and pacing."""

    run: RentalRun
    lookup: AttemptLookup
    resolved: Resolved
    sleep: Callable[[float], None]


@dataclass(slots=True)
class Findings:
    """What one cleanup call adopted, saw, left uncommitted and had to stop on."""

    adopted: list[Target] = field(default_factory=list)
    stopped: dict[ResourceKind, Result] = field(default_factory=dict)
    seen: CompleteNegative | Undecided | None = None
    seen_at: Stamp | None = None
    late: Target | None = None
    retry: ResourceKind | None = None
    looked: bool = False  # the one user list read ahead of an instance delete


def read_work(run: RentalRun) -> Cleanup:
    """Load the rental's cleanup evidence from a fresh shared snapshot."""
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        return cleanup_state(db, run.attempt.op_id)


def decide(run: RentalRun) -> Decision:
    """Take the latest stamp, since every earlier commit moved it."""
    stamp = local_evidence(run.owner.root).observed
    return Decision(stamp, run.proof, run.clock())


def unidentified(work: Cleanup) -> Origin | None:
    """Return the instance creation whose ID is still unknown, if any."""
    origin = work.instance
    return origin if origin is not None and origin.identity is None else None


def watch(c: Cleaner, origin: Origin, found: Findings, *, commit: bool = True) -> bool:
    """Look the label up once; bind a unique match as recovered under the lock.

    Without the lock (``commit`` false) a match is only reported as ``late``.
    """
    run = c.run
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        attempt = read_attempt(db, origin.attempt_id)
    seen, stamp = observed(run.owner.root, attempt, c.lookup)
    if not isinstance(seen, ExactMatch):
        found.seen, found.seen_at = seen, stamp
        return False
    if not commit:
        found.late = seen.value
        return False
    run.owner.activity.require_current(attempt.op_id)
    with saving(run, attempt, seen.value.identity.native_id):
        pins = inspect_pins(run.owner.root / "active")
        observation = Observation(seen.value, run.clock(), pins)
        result = CreationResult(attempt.attempt_id, observation, Provenance.RECOVERED)
        with installation(run.owner.root, run.owner) as tree:
            record_result(tree.path, tree, stamp, run.proof, result)
    found.adopted.append(seen.value)
    return True
