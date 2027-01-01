#!/usr/bin/env python3
# Imported by the preflight creation reader: only a saved price is damaged.
"""A command is named only where it still finds what it needs."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_gaps import READ_ERRORS
from compute_ops.core.recovery.preflight_step_types import StepKind
from compute_ops.core.state.attempt_operation import operation_of
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.attempts import Attempt


def _release(db: sqlite3.Connection, attempt: Attempt) -> StepKind:
    """Release an unresolved creation, which needs the record of its operation."""
    operation_of(db, attempt)
    if attempt.quote.kind is ResourceKind.VOLUME:
        return StepKind.SETTLE_UNPRICED_VOLUME
    return StepKind.SETTLE_UNPRICED_INSTANCE


def _destroy(
    db: sqlite3.Connection, attempt: Attempt, *, misfit: bool
) -> StepKind | None:
    """Destroy a confirmed instance; a forgotten one only while it is listed.

    Records which do not fit together are discarded by force first. Removing a
    recorded one continues its rental, which needs the record of its operation.
    """
    if attempt.result_id is None:
        return None
    if misfit:
        return StepKind.CHECK_DAMAGED_INSTANCE
    ref = ResourceId(attempt.provider, attempt.result_id)
    if recorded(db, ref, ResourceKind.INSTANCE) is None:
        return StepKind.DESTROY_UNPRICED_FORGOTTEN
    operation_of(db, attempt)
    return StepKind.DESTROY_UNPRICED_INSTANCE


def unpriced_step(
    db: sqlite3.Connection, attempt: Attempt, *, misfit: bool
) -> StepKind | None:
    """Name the step for a creation of which only a price is damaged, if one fits."""
    try:
        if attempt.status is AttemptStatus.CONFIRMED:
            return _destroy(db, attempt, misfit=misfit)
        return _release(db, attempt)
    except READ_ERRORS:
        return None
