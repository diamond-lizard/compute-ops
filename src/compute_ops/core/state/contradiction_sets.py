#!/usr/bin/env python3
# Imported by the contradiction search: gather each connected set of records.
"""Only reads; ``Records.contradictory`` alone says what contradicts."""

from typing import TYPE_CHECKING, Final, NamedTuple

from compute_ops.core.state.instance_found import Records
from compute_ops.core.state.instance_records import (
    Row,
    all_rows,
    loose_keys,
    rows_naming,
)
from compute_ops.core.state.instance_selection import records_of
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.instance_records import Key

# An instance record, or an active host-key entry which no record holds.
type Member = Row | tuple[str, Key]

_UNHELD: Final = (
    "SELECT label FROM attempt a WHERE kind = 'instance' AND status = 'confirmed' "
    "AND provider = ? AND result_id = ? AND NOT EXISTS "
    "(SELECT 1 FROM resource r WHERE r.attempt_id = a.attempt_id) ORDER BY label"
)


class Attempted(NamedTuple):
    """What a rental attempt says about an instance which has no record."""

    provider: str
    native_id: str
    label: str


def _loose(db: sqlite3.Connection) -> list[tuple[str, Key]]:
    """Read the unheld host-key entries which contradict on their own."""
    query = "SELECT DISTINCT provider FROM pin_slot WHERE state = 'active'"
    return [
        (provider, key)
        for (provider,) in db.execute(query).fetchall()
        for key in loose_keys(db, provider)
        if Records(provider, key.instance_id, None, (), (key,)).contradictory
    ]


def _mixed(db: sqlite3.Connection, row: Row) -> set[Member]:
    """Return the record and those mixed in with it, if they contradict."""
    found: set[Member] = set()
    for provider in {row.provider, row.key_provider, row.made_by}:
        if provider is None:
            continue
        records = records_of(db, ResourceId(provider, row.native_id), row)
        if records.contradictory:
            found |= {row, *records.others}
    return found


def _joined(parts: list[set[Member]]) -> list[set[Member]]:
    """Merge the parts which share a member."""
    sets: list[set[Member]] = []
    for part in filter(None, parts):
        shared = [found for found in sets if not found.isdisjoint(part)]
        apart = [found for found in sets if found.isdisjoint(part)]
        sets = [*apart, part.union(*shared)]
    return sets


def unheld_attempts(
    db: sqlite3.Connection, keys: list[tuple[str, Key]]
) -> tuple[Attempted, ...]:
    """Read the confirmed instance attempts of these IDs which no record holds."""
    return tuple(
        Attempted(provider, key.instance_id, label)
        for provider, key in keys
        for (label,) in db.execute(_UNHELD, (provider, key.instance_id))
    )


def contradicting_sets(db: sqlite3.Connection) -> list[set[Member]]:
    """Read every connected set of contradicting records, from one snapshot."""
    rows, loose = all_rows(db), _loose(db)
    # A consistent record shares no ID with another consistent one.
    if not loose and all(row.consistent for row in rows):
        return []
    parts = [_mixed(db, row) for row in rows]
    parts += [
        {(provider, key), *rows_naming(db, provider, key.instance_id)}
        for provider, key in loose
    ]
    return _joined(parts)
