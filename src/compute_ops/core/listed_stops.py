#!/usr/bin/env python3
# Imported by the returned instance check and reports: listed instances which stop.
"""Returned instances first, then those only their label knows; each named once."""

from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.exit_text import describe_unrecorded
from compute_ops.core.returned_text import describe_returned
from compute_ops.core.state.keeping_obstacle import keeping_obstacle
from compute_ops.core.state.returned_instances import returned_instances
from compute_ops.core.state.unrecorded_instances import complete, unrecorded_instances
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Mapping

    from compute_ops.core.state.obstacle_types import Obstacle
    from compute_ops.core.state.returned_value import Returned
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.provider_inventory import InstanceInfo


class Stop(NamedTuple):
    """One listed instance, its wording and, if it returned, what state knows."""

    ref: ResourceId
    text: str
    obstacle: Obstacle | None
    returned: Returned | None = None


def _kept_as(item: Returned, prefix: str) -> str | None:
    """Name the label adoption would see: the listed one, else the expected one."""
    return item.label if complete(item.label, prefix) else item.expected


def listed_stops(
    db: sqlite3.Connection,
    provider: str,
    listed: Mapping[ResourceId, InstanceInfo],
    tool: ToolIdentity,
    *,
    complete_listing: bool = True,
) -> tuple[Stop, ...]:
    """Name each listed instance which stops a rental, each one once.

    Only a complete listing shows returns; a partial one still shows records
    that are missing.
    """
    labels = {ref: row.label for ref, row in listed.items()}
    prefix, found = tool.label_prefix, dict[ResourceId, Stop]()
    returned = (
        returned_instances(db, provider, labels.items()) if complete_listing else ()
    )
    for item in returned:
        ref = item.instance
        obstacle = keeping_obstacle(db, ref, _kept_as(item, prefix), labels.items())
        text = describe_returned(item, listed[ref].compute_rate, tool, obstacle)
        found[ref] = Stop(ref, text, obstacle, item)
    for ref, label in unrecorded_instances(db, provider, labels, prefix):
        if ref in found:
            continue
        obstacle = keeping_obstacle(db, ref, label, labels.items())
        rate = listed[ref].compute_rate
        text = describe_unrecorded(ref, label, rate, tool, obstacle)
        found[ref] = Stop(ref, text, obstacle)
    return tuple(found.values())
