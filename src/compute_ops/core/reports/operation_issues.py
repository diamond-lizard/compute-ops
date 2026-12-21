#!/usr/bin/env python3
# Classify unfinished local work and leftover host keys from one observed frame.
"""Only holderless work is reported; running and unknown work never is."""

from typing import TYPE_CHECKING

from compute_ops.core.reconcile_keys import orphaned
from compute_ops.core.reports.operation_issue_items import (
    creation,
    destruction,
    orphan,
)
from compute_ops.core.reports.operation_issue_stop import interrupted
from compute_ops.core.reports.operation_issue_work import incomplete
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.operation_probe import Liveness

if TYPE_CHECKING:
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.state.operation_observations import ObservedOperation
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.snapshots import ReportEvidence

_OPEN = (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR)


def _of(item: ObservedOperation, records: tuple[Resource, ...]) -> list[Issue]:
    """Prefer specific issues; an interruption covers only what they leave."""
    work = item.work
    stage = work.outcome.stage
    found = [creation(a, stage) for a in work.attempts if a.status in _OPEN]
    found += [
        destruction(d, stage)
        for d in work.deletions
        if d.in_flight or d.delete_id in work.uncertain_deletes
    ]
    if item.liveness is Liveness.INACTIVE:
        found += incomplete(work, records)
        if not found:
            found.append(interrupted(work))
    return found


def operation_issues(evidence: ReportEvidence) -> tuple[Issue, ...]:
    """Classify from local evidence alone; no provider listing can excuse these."""
    found: list[Issue] = []
    for item in evidence.operations:
        if item.liveness not in (Liveness.ACTIVE, Liveness.UNKNOWN):
            found += _of(item, evidence.inventory.resources)
    busy = any(i.liveness is Liveness.ACTIVE for i in evidence.operations)
    found += [orphan(key) for key in orphaned(evidence.inventory, busy=busy)]
    return tuple(found)
