#!/usr/bin/env python3
# Import to add machines to the blacklist or to remove them.
"""The caller owns the transaction. Reason and message are bounded, not the ID."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from compute_ops.core.ssh_wording import bounded_line, shown_line
from compute_ops.core.state.blacklist_reads import listed
from compute_ops.core.state.blacklist_types import BlacklistEntry, ProgramReport

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.core.state.machine_ids import MachineIds

_REMOVE: Final = (
    "DELETE FROM blacklist WHERE provider = ? AND machine_id BETWEEN ? AND ?"
)


@dataclass(frozen=True, slots=True)
class Addition:
    """The entries one call put on the list, and those it found there."""

    added: tuple[BlacklistEntry, ...]
    already_listed: tuple[BlacklistEntry, ...]


def columns(
    entry: BlacklistEntry,
) -> tuple[str, int, int, str, str, str | None, str | None]:
    """Return the values of the stored row, in the order of the table."""
    report = entry.report
    return (
        entry.machine.provider,
        entry.machine.machine_id,
        entry.added_at,
        entry.added_by.value,
        entry.reason,
        None if report is None else report.instance_id,
        None if report is None else report.provider_message,
    )


def bounded(entry: BlacklistEntry) -> BlacklistEntry:
    """Bound the reason and message to one printable line; mask only the message.

    The instance ID is kept as given.
    """
    report = entry.report
    if report is not None:
        said = shown_line(report.provider_message)
        report = ProgramReport(report.instance_id, said)
    return replace(entry, reason=bounded_line(entry.reason), report=report)


def insert_bounded(db: sqlite3.Connection, entry: BlacklistEntry) -> None:
    """Store an entry as it is; its text must be bounded and the machine unlisted."""
    db.execute(
        "INSERT INTO blacklist (provider, machine_id, added_at, added_by, reason, "
        "instance_id, provider_message) VALUES (?, ?, ?, ?, ?, ?, ?)",
        columns(entry),
    )


def add_to_blacklist(
    db: sqlite3.Connection, entries: Iterable[BlacklistEntry]
) -> Addition:
    """List each machine; a machine already listed keeps its entry unchanged.

    The returned entries hold the text as stored. An existing entry which cannot
    be read raises, so that the caller's transaction is rolled back.
    """
    added: list[BlacklistEntry] = []
    found: list[BlacklistEntry] = []
    for entry in entries:
        existing = listed(db, entry.machine)
        if existing is not None:
            found.append(existing)
            continue
        stored = bounded(entry)
        insert_bounded(db, stored)
        added.append(stored)
    return Addition(tuple(added), tuple(found))


def remove_from_blacklist(
    db: sqlite3.Connection, provider: str, machine_ids: MachineIds
) -> int:
    """Remove the entries of these machines and return how many there were.

    No entry is read, so that a damaged one can be removed too.
    """
    return sum(
        db.execute(_REMOVE, (provider, low, high)).rowcount
        for low, high in machine_ids.ranges
    )
