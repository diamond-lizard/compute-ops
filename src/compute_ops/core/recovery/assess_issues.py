#!/usr/bin/env python3
# Translate reported issues, label claims and the live facts of each finding.
"""An issue type without an explicit disposition blocks recovery."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.recovery.assess_types import Code, Finding
from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.resource_keys import key_of
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import VolumeInfo

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from compute_ops.core.recovery.assess_coverage import Observed
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.snapshots import ReportEvidence

REPORTED = {
    IssueType.UNRECORDED_RESOURCE: Code.UNRECORDED_RESOURCE,
    IssueType.LATE_RESOURCE: Code.LATE_RESOURCE,
    IssueType.ORPHANED_HOST_KEY: Code.ORPHANED_HOST_KEY,
}
# The assessment derives these from the evidence itself, because the report omits
# retired, running and unknown work and cannot see whether a target is still live.
DERIVED = frozenset(
    {
        IssueType.UNEXPECTED_DISAPPEARANCE,
        IssueType.GONE_AFTER_DESTROY,
        IssueType.DESTROY_FAILED,
        IssueType.DESTROY_UNCERTAIN,
        IssueType.UNRESOLVED_CREATION,
        IssueType.INCOMPLETE_READINESS,
        IssueType.INTERRUPTED_OPERATION,
        IssueType.UNSEEN_INSTANCE,
    }
)


def issue_findings(issues: Iterable[Issue]) -> Iterator[Finding]:
    """Keep the identity each issue established; never invent a missing one."""
    for issue in issues:
        if issue.type in DERIVED:
            continue
        code = REPORTED.get(issue.type, Code.UNCLASSIFIED)
        yield Finding(
            code=code,
            provider=issue.provider,
            kind=issue.kind,
            ref=issue.ref,
            attempt_id=issue.attempt_id,
            operation_id=issue.operation_id,
            pin_name=issue.pin_name,
            label=issue.label,
            detail=str(issue.type) if code is Code.UNCLASSIFIED else None,
        )


def claim_findings(evidence: ReportEvidence, observed: Observed) -> Iterator[Finding]:
    """Block when a live label contradicts the resource the history names."""
    attempts = (a for item in evidence.operations for a in item.work.attempts)
    named: dict[Key, str] = {
        (a.provider, a.quote.kind, a.result_id): a.label
        for a in attempts
        if a.status is AttemptStatus.CONFIRMED and a.result_id is not None
    }
    for item in evidence.inventory.resources:
        named[key_of(item.target.identity, item.target.kind)] = item.target.label
    claimed = {(key[0], key[1], label) for key, label in named.items()}
    for key, row in sorted(observed.rows.items()):
        provider, kind, native = key
        if key in named:
            suspect = row.label != named[key]
        else:
            suspect = (provider, kind, row.label) in claimed
        if suspect:
            ref = ResourceId(provider, native)
            yield Finding.target(Code.UNCERTAIN_OWNERSHIP, kind, ref)


def described(found: Finding, observed: Observed) -> Finding:
    """Attach the current label and rates of the finding's exact live resource."""
    if found.ref is None or found.kind is None:
        return found
    row = observed.rows.get(key_of(found.ref, found.kind))
    if row is None:
        return found
    if isinstance(row, VolumeInfo):
        size = row.size_gb
        return replace(found, label=row.label, rate=row.storage_rate, size_gb=size)
    rate, moved = row.compute_rate, row.bandwidth
    return replace(found, label=row.label, rate=rate, bandwidth=moved)
