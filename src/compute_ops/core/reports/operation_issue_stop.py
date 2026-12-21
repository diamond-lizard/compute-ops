#!/usr/bin/env python3
# Build the issue for unfinished inactive work that nothing more specific explains.
"""The stage names the target; two pending deletions never pick one arbitrarily."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.state.deletion_types import DeleteOutcome

if TYPE_CHECKING:
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.operation_observations import Work


def _target(work: Work) -> Deletion | None:
    """Pick the one pending deletion the stage names; ambiguity yields none."""
    stage = work.outcome.stage
    named = [
        d
        for d in work.deletions
        if d.outcome is DeleteOutcome.PENDING
        and d.retired_at is None
        and d.resolved_at is None
        and stage in ("deletion", f"cleanup_{d.kind.value}")
    ]
    return named[0] if len(named) == 1 else None


def interrupted(work: Work) -> Issue:
    """Report the stage and, when exact, the authority and budget left."""
    pending = _target(work)
    outcome = work.outcome
    return Issue(
        IssueType.INTERRUPTED_OPERATION,
        provider=outcome.provider,
        kind=None if pending is None else pending.kind,
        ref=None if pending is None else pending.identity,
        operation_id=outcome.op_id,
        stage=outcome.stage,
        remaining=None if pending is None else pending.remaining,
        delete_id=None if pending is None else pending.delete_id,
        at=None if pending is None else pending.authorized_at,
        action=(
            f"Operation stopped at stage {outcome.stage} with no process running; "
            "recover or retire it before any new spending"
        ),
    )
