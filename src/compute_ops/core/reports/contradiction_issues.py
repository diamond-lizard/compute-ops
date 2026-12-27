#!/usr/bin/env python3
# Imported by the report service: one issue for each set of contradicting records.
"""Such an issue has no command field; its advice names only forced forgetting."""

from typing import TYPE_CHECKING

from compute_ops.core.contradiction_text import told
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Iterable

    from compute_ops.core.state.contradictory_records import Contradiction
    from compute_ops.core.tool_identity import ToolIdentity


def contradiction_issues(
    found: Iterable[Contradiction], tool: ToolIdentity
) -> tuple[Issue, ...]:
    """Report each set, whether or not anything else concerns its instances."""
    return tuple(
        Issue(
            IssueType.CONTRADICTORY_RECORDS,
            misfit=True,
            provider=item.ref.provider,
            kind=ResourceKind.INSTANCE,
            ref=item.ref,
            label=item.label,
            action=told(item, tool.command_name),
        )
        for item in found
    )
