#!/usr/bin/env python3
# Imported by the returned issues: mark what concerns a damaged instance record.
"""A marked issue has no command field; its advice names only forced forgetting."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.instance_names import qualified
from compute_ops.core.misfit_text import unfit
from compute_ops.core.reports.absence_issues import DELETED
from compute_ops.core.reports.issues import IssueType
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Container

    from compute_ops.core.reports.issues import Issue
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.identity import ResourceId


def _advised(action: str | None, advice: str) -> str:
    """Keep what was established, except where it names a command."""
    if action is None or action == DELETED:
        return advice
    return f"{action.removesuffix('.')}. {advice}"


def marked(issue: Issue, misfits: Container[ResourceId], tool: ToolIdentity) -> Issue:
    """Mark an issue about an instance in ``misfits``; any other is unchanged.

    An unseen instance is only marked, as its own wording follows the mark.
    """
    ref = issue.ref
    if issue.kind is not ResourceKind.INSTANCE or ref is None or ref not in misfits:
        return issue
    if issue.type is IssueType.UNSEEN_INSTANCE:
        return replace(issue, misfit=True)
    advice = unfit(tool.command_name, qualified(ref))
    return replace(issue, misfit=True, action=_advised(issue.action, advice))
