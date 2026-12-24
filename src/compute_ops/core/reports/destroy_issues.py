#!/usr/bin/env python3
# Index destruction requests and classify the ones that ran out of tries.
"""Only an ended request on a still-listed target is a failed destruction."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.resource_keys import key_of
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.snapshots import ReportEvidence

FAILED = "Destruction tries are exhausted and it is live; it may still accrue charges."
LISTED = (
    "The provider acknowledged this deletion, but the instance is still listed and "
    "may be billing. Nothing is sent again automatically."
)
# The ``stage`` of an issue about an acknowledged, unconfirmed instance delete.
ACKNOWLEDGED = "delete_acknowledged"


def awaited(item: Deletion) -> bool:
    """Say whether this is an acknowledged instance delete still unconfirmed."""
    unresolved = item.resolved_at is None
    return item.kind is ResourceKind.INSTANCE and item.acknowledged and unresolved


def requests(evidence: ReportEvidence) -> dict[Key, Deletion]:
    """Find each target's latest destruction request among current operations."""
    found = sorted(
        (item for work in evidence.operations for item in work.work.deletions),
        key=lambda item: (item.authorized_at, item.delete_id),
    )
    return {key_of(item.identity, item.kind): item for item in found}


def failed(item: Deletion) -> Issue:
    """Describe an ended request whose target is confirmed live."""
    acked = awaited(item)
    return Issue(
        IssueType.DESTROY_FAILED,
        provider=item.identity.provider,
        kind=item.kind,
        ref=item.identity,
        operation_id=item.op_id,
        delete_id=item.delete_id,
        # Tries left after an acknowledgement can never be used.
        remaining=None if acked else item.remaining,
        at=item.authorized_at,
        stage=ACKNOWLEDGED if acked else None,
        action=LISTED if acked else FAILED,
    )
