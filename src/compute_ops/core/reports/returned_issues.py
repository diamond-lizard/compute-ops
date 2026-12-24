#!/usr/bin/env python3
# Imported by the report service: name each listed instance which state let go of.
"""Reads local state once, against the listing the report already has."""

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.reports.absence_issues import surveyed
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.returned_text import describe_returned, ways_out
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.returned_instances import returned_instances
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import AccountInventory
    from compute_ops.core.state.returned_value import Returned
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import InstanceInfo

_INSTANCE: Final = ResourceKind.INSTANCE

type Found = dict[ResourceId, tuple[Returned, InstanceInfo]]


def _returned(root: Path, inventory: AccountInventory) -> Found:
    """Judge only complete listings of bound, verified accounts."""
    complete = surveyed(inventory)
    listed = {
        provider.name: {row.ref: row for row in provider.instances.rows}
        for provider in inventory.providers
        if (provider.name, _INSTANCE) in complete
    }
    if not any(listed.values()):
        return {}
    with installation(root) as tree, snapshot(tree) as db:
        if stamp(db) != inventory.evidence.observed:
            message = "Installation or local evidence changed; refresh observations"
            raise StateError(message)
        return {
            item.instance: (item, rows[item.instance])
            for name, rows in listed.items()
            for item in returned_instances(
                db, name, ((ref, row.label) for ref, row in rows.items())
            )
        }


def returned_issues(
    root: Path,
    inventory: AccountInventory,
    reported: tuple[Issue, ...],
    tool: ToolIdentity,
) -> tuple[Issue, ...]:
    """Add one issue per returned instance, replacing its unrecorded one.

    A released attempt which turned up keeps its late resource issue, which then
    says that it blocks rentals and how to end that. Every other issue stays.
    """
    back = _returned(root, inventory)
    late = {i.ref for i in reported if i.type is IssueType.LATE_RESOURCE}
    kept: list[Issue] = []
    for issue in reported:
        if issue.kind is not _INSTANCE or issue.ref not in back:
            kept.append(issue)
        elif issue.type is IssueType.LATE_RESOURCE:
            way = ways_out(back[issue.ref][0], tool)
            text = f"{issue.action} It blocks new rentals. {way}"
            kept.append(replace(issue, action=text))
        elif issue.type is not IssueType.UNRECORDED_RESOURCE:
            kept.append(issue)
    added = (
        Issue(
            IssueType.RETURNED_INSTANCE,
            provider=ref.provider,
            kind=_INSTANCE,
            ref=ref,
            attempt_id=item.attempt_id,
            label=item.label,
            at=item.at,
            action=describe_returned(item, row.compute_rate, tool),
        )
        for ref, (item, row) in back.items()
        if ref not in late
    )
    return (*added, *kept)
