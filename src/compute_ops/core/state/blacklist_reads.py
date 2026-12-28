#!/usr/bin/env python3
# Import to look up one blacklisted machine or to list all of them.
"""The caller owns the snapshot or transaction these reads run in."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.blacklist_types import (
    AddedBy,
    BlacklistEntry,
    Machine,
    ProgramReport,
)
from compute_ops.core.state.damaged_record import UnreadableRecordError

if TYPE_CHECKING:
    import sqlite3

# The last two are NULL unless the program added the entry.
type _Row = tuple[str, int, int, str, str, str | None, str | None]

_ALL: Final = (
    "SELECT provider, machine_id, added_at, added_by, reason, instance_id, "
    "provider_message FROM blacklist ORDER BY provider, machine_id"
)
_ONE: Final = (
    "SELECT provider, machine_id, added_at, added_by, reason, instance_id, "
    "provider_message FROM blacklist WHERE provider = ? AND machine_id = ?"
)


def _report(
    added_by: AddedBy, instance_id: str | None, said: str | None
) -> ProgramReport | None:
    """Require both parts of a program entry and neither of an operator's."""
    if added_by is AddedBy.PROGRAM and instance_id is not None and said is not None:
        return ProgramReport(instance_id, said)
    if added_by is AddedBy.OPERATOR and instance_id is None and said is None:
        return None
    message = "The provider report does not fit who added the entry"
    raise ValueError(message)


def _entry(row: _Row) -> BlacklistEntry:
    """Turn one stored row into a validated entry; a damaged row raises."""
    provider, machine_id, added_at, added_by, reason, instance_id, said = row
    try:
        return BlacklistEntry(
            machine=Machine(provider, machine_id),
            added_at=added_at,
            reason=reason,
            report=_report(AddedBy(added_by), instance_id, said),
        )
    except (ValueError, TypeError) as error:
        message = "A machine blacklist entry cannot be read"
        raise UnreadableRecordError(message) from error


def listed(db: sqlite3.Connection, machine: Machine) -> BlacklistEntry | None:
    """Return the entry of this provider's machine, or None if it is not listed."""
    row = db.execute(_ONE, (machine.provider, machine.machine_id)).fetchone()
    return None if row is None else _entry(row)


def blacklist(db: sqlite3.Connection) -> tuple[BlacklistEntry, ...]:
    """Return every entry, ordered by provider and then by machine number."""
    return tuple(_entry(row) for row in db.execute(_ALL))
