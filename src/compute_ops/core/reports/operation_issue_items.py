#!/usr/bin/env python3
# Build the issues that one attempt or deletion explains.
"""A known candidate or instance is kept; a missing one is never invented."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.release_line import release_line
from compute_ops.core.reports.destroy_issues import ACKNOWLEDGED, awaited
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.state.unproven_ids import unproven_id
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.deletions import Deletion


def creation(attempt: Attempt, stage: str) -> Issue:
    """Report a creation whose outcome is unknown, with its candidate if recorded."""
    native, kind = unproven_id(attempt), attempt.quote.kind
    look = f"look for a resource labelled {attempt.label} at the provider"
    if kind is ResourceKind.VOLUME:
        label = attempt.label
        look = f"check your volumes at the provider, which may not show label {label},"
    command = DEFAULT_TOOL_IDENTITY.command_name
    release = release_line(attempt.attempt_id, kind, command)
    return Issue(
        IssueType.UNRESOLVED_CREATION,
        provider=attempt.provider,
        kind=kind,
        ref=None if native is None else ResourceId(attempt.provider, native),
        attempt_id=attempt.attempt_id,
        operation_id=attempt.op_id,
        stage=stage,
        action=f"Creation outcome unknown; {look} before renting again. {release}",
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
                "seen, forgotten, or the next rental or destroy-instance reads a "
                "complete list without it, with a key that sees every instance "
                "(a report settles nothing)"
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
