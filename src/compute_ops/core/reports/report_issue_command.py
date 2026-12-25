#!/usr/bin/env python3
# Build the exact recovery command an issue supports, as separate arguments.
"""Derived from the issue's type, kind and reference, never from its advice text."""

from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.destroy_issues import ACKNOWLEDGED
from compute_ops.core.reports.issues import IssueType

if TYPE_CHECKING:
    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.tool_identity import ToolIdentity


def issue_command(issue: Issue, tool: ToolIdentity) -> tuple[str, ...] | None:
    """Return the safe command for an issue, or None when only advice exists.

    A destroy command starts a fresh confirmation; it never passes ``--yes``.
    """
    if issue.kind is None or issue.ref is None or issue.misfit:
        return None
    target = qualified(issue.ref)
    if issue.type is IssueType.GONE_AFTER_DESTROY and issue.stage != ACKNOWLEDGED:
        return (tool.command_name, "forget", f"--{issue.kind.value}", target)
    destroyed = (
        IssueType.GONE_AFTER_DESTROY,
        IssueType.DESTROY_FAILED,
        IssueType.RETURNED_INSTANCE,
    )
    if issue.type in destroyed:
        return (tool.command_name, f"destroy-{issue.kind.value}", target)
    return None
