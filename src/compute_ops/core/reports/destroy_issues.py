#!/usr/bin/env python3
# Index destruction requests and classify the ones that ran out of tries.
"""Only an exhausted request on a still-listed target is a failed destruction."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.resource_keys import key_of

if TYPE_CHECKING:
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.snapshots import ReportEvidence

FAILED = "Destruction tries are exhausted and it is live; it may still accrue charges."


def requests(evidence: ReportEvidence) -> dict[Key, Deletion]:
    """Find each target's latest destruction request among current operations."""
    found = sorted(
        (item for work in evidence.operations for item in work.work.deletions),
        key=lambda item: (item.authorized_at, item.delete_id),
    )
    return {key_of(item.identity, item.kind): item for item in found}


def failed(item: Deletion) -> Issue:
    """Describe an exhausted request whose target is confirmed live."""
    return Issue(
        IssueType.DESTROY_FAILED,
        provider=item.identity.provider,
        kind=item.kind,
        ref=item.identity,
        operation_id=item.op_id,
        delete_id=item.delete_id,
        remaining=item.remaining,
        at=item.authorized_at,
        action=FAILED,
    )
