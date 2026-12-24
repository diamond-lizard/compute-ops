#!/usr/bin/env python3
# Classify unfinished local work and leftover host keys from one observed frame.
"""Only holderless work is reported; running and unknown work never is."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.operation_issue_items import creation, destruction
from compute_ops.core.reports.operation_issue_stop import interrupted
from compute_ops.core.reports.operation_issue_work import incomplete
from compute_ops.core.reports.report_orphan_keys import orphan_keys
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.state.operation_observations import ObservedOperation
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.snapshots import ReportEvidence
    from compute_ops.providers.base.identity import ResourceId

_OPEN = (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR)
_INSTANCE = ResourceKind.INSTANCE


def _of(
    item: ObservedOperation,
    records: tuple[Resource, ...],
    unseen: frozenset[ResourceId],
) -> list[Issue]:
    """Prefer specific issues; an interruption covers only what they leave."""
    work = item.work
    stage = work.outcome.stage
    found = [creation(a, stage) for a in work.attempts if a.status in _OPEN]
    found += [
        destruction(d, stage, unseen=d.identity in unseen and d.kind is _INSTANCE)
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
    pending = evidence.inventory.facts.unseen_instances
    unseen = frozenset(item.instance for item in pending)
    for item in evidence.operations:
        if item.liveness not in (Liveness.ACTIVE, Liveness.UNKNOWN):
            found += _of(item, evidence.inventory.resources, unseen)
    found += orphan_keys(evidence.inventory, evidence.operations)
    return tuple(found)
