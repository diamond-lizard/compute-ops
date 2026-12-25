#!/usr/bin/env python3
# Imported by the rental check and by release questions: what has no record.
"""A listed instance without a record is shown, never matched, whatever its label."""

from typing import TYPE_CHECKING, Final, NamedTuple

from compute_ops.core.exit_text import current_rate
from compute_ops.core.instance_names import qualified
from compute_ops.core.reports.report_text import line_safe
from compute_ops.core.state.resources import recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import InstanceInfo

UNREAD_NOTE: Final = (
    "The instance listing could not be read completely, so instances without a "
    "local record are not shown here."
)
_HEADING: Final = "Listed instances without a local record:"
_ADVICE: Final = (
    "One of them may be the instance of an earlier unclear request whose label "
    "was changed; others may be your own or belong to another state directory. "
    "Check them in the provider's console first."
)


class Unrecorded(NamedTuple):
    """The instances shown and the text showing them; both empty when none."""

    refs: frozenset[ResourceId] = frozenset()
    text: str = ""


def _line(row: InstanceInfo) -> str:
    label = f"label {line_safe(row.label)}" if row.label else "no label"
    return f"  {qualified(row.ref)} ({label}): {current_rate(row.compute_rate)}"


def listed_without_record(
    db: sqlite3.Connection, provider: str, rows: Iterable[InstanceInfo]
) -> Unrecorded:
    """Word each of ``rows`` from ``provider`` which has no current record.

    ``db`` is a snapshot of the state and ``rows`` come from one listing.
    """
    instance = ResourceKind.INSTANCE
    found = [
        row
        for row in rows
        if row.ref.provider == provider and recorded(db, row.ref, instance) is None
    ]
    if not found:
        return Unrecorded()
    text = "\n".join([_HEADING, *map(_line, found), _ADVICE])
    return Unrecorded(frozenset(row.ref for row in found), text)
