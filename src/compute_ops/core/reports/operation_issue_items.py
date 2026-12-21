#!/usr/bin/env python3
# Build the issues that one attempt, deletion or leftover pin file explains.
"""A known candidate or instance is kept; a missing one is never invented."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.reconcile_work_types import OrphanedKey
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.deletions import Deletion


def creation(attempt: Attempt, stage: str) -> Issue:
    """Report a creation whose outcome is unknown, with its candidate if recorded."""
    native = attempt.candidate_id
    return Issue(
        IssueType.UNRESOLVED_CREATION,
        provider=attempt.provider,
        kind=attempt.quote.kind,
        ref=None if native is None else ResourceId(attempt.provider, native),
        attempt_id=attempt.attempt_id,
        operation_id=attempt.op_id,
        stage=stage,
        action=(
            f"Creation outcome unknown; look for a resource labelled "
            f"{attempt.label} at the provider before renting again"
        ),
    )


def destruction(item: Deletion, stage: str) -> Issue:
    """Report a delete whose effect cannot be established, never a refusal."""
    return Issue(
        IssueType.DESTROY_UNCERTAIN,
        provider=item.identity.provider,
        kind=item.kind,
        ref=item.identity,
        operation_id=item.op_id,
        stage=stage,
        remaining=item.remaining,
        delete_id=item.delete_id,
        action=(
            f"Deletion of {qualified(item.identity)} may have taken effect; "
            "verify it at the provider before authorizing another try"
        ),
    )


def orphan(key: OrphanedKey) -> Issue:
    """Name the file always; name an instance only when a slot record does."""
    ref = key.instance
    return Issue(
        IssueType.ORPHANED_HOST_KEY,
        provider=None if ref is None else ref.provider,
        kind=None if ref is None else ResourceKind.INSTANCE,
        ref=ref,
        pin_name=key.name,
        action=(
            f"No instance record explains pin file {key.name}; "
            "inspect it and remove it only if it is stale"
        ),
    )
