#!/usr/bin/env python3
# Imported by the returned issues: mark what concerns a damaged instance record.
"""A marked issue offers no command, and its advice names none."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.misfit_text import CANNOT_KEEP
from compute_ops.core.reports.absence_issues import DELETED
from compute_ops.core.reports.issues import IssueType
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Container

    from compute_ops.core.reports.issues import Issue
    from compute_ops.providers.base.identity import ResourceId


def _advised(action: str | None) -> str:
    """Keep what was established, except where it names a command."""
    if action is None or action == DELETED:
        return CANNOT_KEEP
    return f"{action.removesuffix('.')}. {CANNOT_KEEP}"


def marked(issue: Issue, misfits: Container[ResourceId]) -> Issue:
    """Mark an issue about an instance in ``misfits``; any other is unchanged.

    An unseen instance is only marked, as its own wording follows the mark.
    """
    if issue.kind is not ResourceKind.INSTANCE or issue.ref not in misfits:
        return issue
    if issue.type is IssueType.UNSEEN_INSTANCE:
        return replace(issue, misfit=True)
    return replace(issue, misfit=True, action=_advised(issue.action))
