#!/usr/bin/env python3
# Stop real operations at a stage for the report issue tests with make pytest.
"""A writer that has left gives real inactive evidence; only values are rebuilt."""

from dataclasses import replace
from typing import TYPE_CHECKING

from installation_support import install
from observation_support import advance
from pin_support import slot_file

from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import observe
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.operation_probe import Liveness
    from compute_ops.core.state.snapshots import ReportEvidence


def stopped(root: Path, stage: str) -> ReportEvidence:
    """Leave the first rental at a stage with its writer gone, then observe."""
    install(root)
    slot_file(root).unlink()
    with writer(root) as owner:
        advance(owner, stage)
    return observe(root)


def seen_as(seen: ReportEvidence, liveness: Liveness) -> ReportEvidence:
    """Return the same single operation under a different liveness reading."""
    (item,) = seen.operations
    return replace(seen, operations=(replace(item, liveness=liveness),))


def with_candidate(seen: ReportEvidence, native_id: str) -> ReportEvidence:
    """Return the evidence as if the open attempt already named a candidate."""
    (item,) = seen.operations
    attempts = tuple(replace(a, candidate_id=native_id) for a in item.work.attempts)
    work = replace(item.work, attempts=attempts)
    return replace(seen, operations=(replace(item, work=work),))


def two_pending(seen: ReportEvidence, stage: str) -> ReportEvidence:
    """Give the one rental pending instance and volume deletions at a stage."""
    (item,) = seen.operations
    (first,) = item.work.deletions
    open_ = replace(first, outcome=DeleteOutcome.PENDING, resolved_at=None)
    other = replace(open_, delete_id="other", kind=ResourceKind.VOLUME)
    outcome = replace(item.work.outcome, stage=stage)
    work = replace(item.work, outcome=outcome, deletions=(open_, other))
    return replace(seen, operations=(replace(item, work=work),))
