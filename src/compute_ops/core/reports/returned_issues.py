#!/usr/bin/env python3
# Imported by the report service: word the listed instances which stop rentals.
"""Reads local state once, against the listing the report already has."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.reports.listed_stop_rows import stopping
from compute_ops.core.reports.misfit_issues import marked
from compute_ops.core.reports.unseen_issues import with_exits
from compute_ops.core.returned_text import ways_out
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.listed_stops import Stop
    from compute_ops.core.reports.inventory_results import AccountInventory
    from compute_ops.core.tool_identity import ToolIdentity

_INSTANCE: Final = ResourceKind.INSTANCE


def _reworded(issue: Issue, stop: Stop, tool: ToolIdentity) -> Issue | None:
    """Reword or drop an issue about an instance which stops rentals."""
    returned = stop.returned
    if returned is None:
        if issue.type is not IssueType.UNRECORDED_RESOURCE:
            return issue
        return replace(issue, action=f"{stop.text} It blocks new rentals.")
    if issue.type is IssueType.LATE_RESOURCE:
        way = ways_out(returned, tool, stop.obstacle)
        return replace(issue, action=f"{issue.action} It blocks new rentals. {way}")
    return None if issue.type is IssueType.UNRECORDED_RESOURCE else issue


def returned_issues(
    root: Path,
    inventory: AccountInventory,
    reported: tuple[Issue, ...],
    tool: ToolIdentity,
) -> tuple[Issue, ...]:
    """Add one issue per returned instance, replacing its unrecorded one.

    A released attempt which turned up keeps its late resource issue, which then
    says that it blocks rentals and how to end that. An unrecorded instance says
    the same, and an unseen one names its two commands. Every other issue stays.
    No issue about an instance whose saved records disagree offers a command.
    """
    stops = stopping(root, inventory, tool)
    misfits = inventory.evidence.inventory.facts.misfits
    back = {ref: stop for ref, stop in stops.items() if stop.returned}
    late = {i.ref for i in reported if i.type is IssueType.LATE_RESOURCE}
    kept: list[Issue] = []
    for found in reported:
        named = with_exits(marked(found, misfits, tool), tool)
        issue: Issue | None = named
        if found.kind is _INSTANCE and found.ref in stops:
            issue = _reworded(named, stops[found.ref], tool)
        if issue is not None:
            kept.append(issue)
    added = (
        Issue(
            IssueType.RETURNED_INSTANCE,
            misfit=ref in misfits,
            provider=ref.provider,
            kind=_INSTANCE,
            ref=ref,
            attempt_id=stop.returned.attempt_id,
            label=stop.returned.label,
            at=stop.returned.at,
            action=stop.text,
        )
        for ref, stop in back.items()
        if stop.returned is not None and ref not in late
    )
    return (*added, *kept)
