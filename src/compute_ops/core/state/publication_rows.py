#!/usr/bin/env python3
# Rewrite individual rows when projecting a source snapshot onto a new installation.
"""Row edits retire unfinished cleanup duties without losing any other column."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.publication_seal import Row


def replace_row(row: sqlite3.Row, **changes: str | int | None) -> Row:
    """Copy a row in column order with the named columns replaced."""
    columns = row.keys()
    return tuple(changes.get(name, row[name]) for name in columns)


def retire_rental(db: sqlite3.Connection, row: sqlite3.Row) -> Row:
    """Retire a rental cleanup duty unless no resource could still need cleanup."""
    if row["cleanup_policy"] not in ("eligible", "required"):
        q = "SELECT 1 FROM attempt WHERE op_id=? AND status IN('unclear','unconfirmed')"
        if db.execute(q, (row["op_id"],)).fetchone() is None:
            return tuple(row)
    volume = row["volume_cleanup"]
    # A volume kept for good stays told apart: see volume_kept.
    if row["attachment"] == "fresh" and row["cleanup_policy"] != "retired":
        volume = "settled" if volume == "retired" else "retired"
    return replace_row(
        row, retry_attempt_id=None, cleanup_policy="retired", volume_cleanup=volume
    )
