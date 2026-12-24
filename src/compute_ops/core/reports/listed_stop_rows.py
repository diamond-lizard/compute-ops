#!/usr/bin/env python3
# Imported by the returned issues: judge the listings a report already has.
"""Local state is read once and must be what the report's frame observed."""

from typing import TYPE_CHECKING

from compute_ops.core.listed_stops import listed_stops
from compute_ops.core.reports.absence_issues import surveyed
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.listed_stops import Stop
    from compute_ops.core.reports.inventory_results import AccountInventory
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.identity import ResourceId


def stopping(
    root: Path, inventory: AccountInventory, tool: ToolIdentity
) -> dict[ResourceId, Stop]:
    """Judge returns only on complete listings of bound, verified accounts."""
    complete = surveyed(inventory)
    listed = {
        provider.name: {row.ref: row for row in provider.instances.rows}
        for provider in inventory.providers
    }
    if not any(listed.values()):
        return {}
    with installation(root) as tree, snapshot(tree) as db:
        if stamp(db) != inventory.evidence.observed:
            message = "Installation or local evidence changed; refresh observations"
            raise StateError(message)
        return {
            stop.ref: stop
            for name, rows in listed.items()
            for stop in listed_stops(
                db,
                name,
                rows,
                tool,
                complete_listing=(name, ResourceKind.INSTANCE) in complete,
            )
        }
