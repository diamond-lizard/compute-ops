#!/usr/bin/env python3
# Look each original unidentified creation of a rental up once under its lock.
"""Only a unique match is recorded; every other answer is only reported."""

from typing import TYPE_CHECKING

from compute_ops.core import rental_recovery_report as report
from compute_ops.core.candidate_evidence import detail
from compute_ops.core.rental_cleanup_lookup import Findings, watch
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.unsaved_create import UnsavedCreateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from compute_ops.core.rental_cleanup_lookup import Cleaner
    from compute_ops.core.state.cleanup_origins import Origin
    from compute_ops.core.state.cleanup_state import Cleanup


def _recheck(c: Cleaner, kind: ResourceKind, origin: Origin) -> report.Seen:
    """Look the label up once; only a unique exact match is recorded as recovered."""
    found, outcome = Findings(), report.Rechecked.UNDECIDED
    try:
        watch(c, origin, found)
    except UnsavedCreateError as error:
        # A match another record already holds stays an unresolved candidate.
        if not isinstance(error.__cause__, PinSlotError | ResourceConflictError):
            raise
        return report.Seen(kind, origin.label, outcome, f"; {error}")
    if found.adopted:
        outcome = report.Rechecked.ADOPTED
    elif isinstance(found.seen, CompleteNegative):
        outcome = report.Rechecked.ABSENT
    named = detail(found.seen, c.run.proof.provider)
    return report.Seen(kind, origin.label, outcome, named)


def recheck_unknown(c: Cleaner, work: Cleanup) -> tuple[report.Seen, ...]:
    """Recheck every original creation whose ID is still unknown."""
    both = ((ResourceKind.INSTANCE, work.instance), (ResourceKind.VOLUME, work.volume))
    return tuple(
        _recheck(c, kind, origin)
        for kind, origin in both
        if origin is not None and origin.identity is None
    )
