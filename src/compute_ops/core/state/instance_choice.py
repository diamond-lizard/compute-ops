#!/usr/bin/env python3
# Imported by forgetting: which instance record an ID selects, if it selects one.
"""An ID selects by what claims it, or by primary key; no record is judged."""

from typing import TYPE_CHECKING

from compute_ops.core.state.instance_records import rows_naming
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.instance_records import Row


class AmbiguousRecordsError(StateError):
    """An ID leads to the records of more than one instance."""


def _claimed_alone(db: sqlite3.Connection, provider: str, row: Row) -> bool:
    """Say whether this record has an ID which no other record or attempt claims."""
    return any(
        all(other == row or own not in other.claims for other in others)
        for own in row.claims
        for others in [rows_naming(db, provider, own)]
    )


def _chosen(db: sqlite3.Connection, provider: str, named: str) -> Row | None:
    """Return the one record this ID selects, or None if it selects no one.

    That is the only record it leads to, or the only one claiming it. Where no
    record claiming it has an ID of its own, it is the record whose own ID it is:
    that selects by primary key and judges nothing.
    """
    rows = rows_naming(db, provider, named)
    if len(rows) == 1:
        return rows[0]
    exact = tuple(row for row in rows if named in row.claims)
    if len(exact) == 1:
        return exact[0]
    if any(_claimed_alone(db, provider, row) for row in exact):
        return None
    own = (provider, named)
    return next((r for r in exact if (r.provider, r.native_id) == own), None)


def chosen_target(db: sqlite3.Connection, provider: str, named: str) -> Row | None:
    """Return the record the ID selects, refusing one which selects no one."""
    rows = rows_naming(db, provider, named)
    if not rows:
        return None
    if (chosen := _chosen(db, provider, named)) is not None:
        return chosen
    found = "; ".join(
        f"instance record {row.provider}:{row.native_id} (label {row.label})"
        for row in rows
    )
    usable = sorted(
        {
            f"{provider}:{own}"
            for row in rows
            for own in row.claims
            if _chosen(db, provider, own) == row
        }
    )
    message = (
        f"More than one instance's records name {provider}:{named}, so compute-ops "
        f"cannot tell which you mean: {found}. Check the Vast console for each ID "
        f"and label, then name one of these IDs instead: {', '.join(usable)}"
    )
    raise AmbiguousRecordsError(message)
