#!/usr/bin/env python3
# Imported with the absence issues and the report: name each unlisted unseen instance.
"""Never a stale record: it was never shown, so nothing says it is gone."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.exit_text import unseen_exits
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.resource_keys import key_of
from compute_ops.core.state.damaged_price import hourly_text
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Iterator

    from compute_ops.core.reports.resource_keys import Key
    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.core.tool_identity import ToolIdentity


def with_exits(issue: Issue, tool: ToolIdentity) -> Issue:
    """Add to an unseen instance's issue the ways which can end its state."""
    if issue.type is not IssueType.UNSEEN_INSTANCE or issue.ref is None:
        return issue
    ways = unseen_exits(tool, issue.ref, misfit=issue.misfit)
    return replace(issue, action=f"{issue.action}. {ways}")


def never_shown(
    pending: Iterable[UnseenInstance], live: Container[Key]
) -> Iterator[Issue]:
    """Report each pending unseen instance which no listing shows."""
    for item in pending:
        if key_of(item.instance, ResourceKind.INSTANCE) in live:
            continue
        yield Issue(
            IssueType.UNSEEN_INSTANCE,
            provider=item.instance.provider,
            kind=ResourceKind.INSTANCE,
            ref=item.instance,
            attempt_id=item.attempt_id,
            label=item.label,
            action=(
                "Never shown by the provider since it was created; it may exist and "
                f"be billing at {hourly_text(item.hourly_rate, item.currency)}. "
                "Check the provider's console"
            ),
        )
