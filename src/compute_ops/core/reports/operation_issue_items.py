#!/usr/bin/env python3
# Build the issues that one attempt or deletion explains.
"""A known candidate or instance is kept; a missing one is never invented."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.destroy_issues import ACKNOWLEDGED, awaited
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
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


def destruction(item: Deletion, stage: str, *, unseen: bool = False) -> Issue:
    """Report a delete whose effect cannot be established, never a refusal."""
    name = qualified(item.identity)
    action = (
        f"Deletion of {name} may have taken effect; "
        "verify it at the provider before authorizing another try"
    )
    acked = awaited(item)
    if acked:
        settles = "no listing has confirmed it"
        if unseen:
            settles = (
                "has never shown the instance, so it stays pending until it is "
                "seen or deliberately forgotten"
            )
        action = (
            f"The provider acknowledged deleting {name}, but {settles}; it may "
            "still be billing. Nothing is sent again automatically"
        )
    return Issue(
        IssueType.DESTROY_UNCERTAIN,
        provider=item.identity.provider,
        kind=item.kind,
        ref=item.identity,
        operation_id=item.op_id,
        stage=ACKNOWLEDGED if acked else stage,
        remaining=None if acked else item.remaining,
        delete_id=item.delete_id,
        action=action,
    )
