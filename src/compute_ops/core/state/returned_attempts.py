#!/usr/bin/env python3
# Imported by returned instance detection: find the attempt behind a listed instance.
"""History is read by its primary key alone; no query walks the archive."""

from typing import TYPE_CHECKING, Final, NamedTuple

if TYPE_CHECKING:
    import sqlite3


class Made(NamedTuple):
    """A confirmed instance attempt, live or archived."""

    attempt_id: str
    op_id: str
    native_id: str
    gone_at: int | None
    archived: int


_LABELLED: Final = (
    "SELECT attempt_id, op_id, result_id, gone_at, 0 FROM attempt "
    "WHERE attempt_id = ? AND provider = ? AND kind = 'instance' "
    "AND status = 'confirmed' AND label = ? "
    "UNION ALL SELECT attempt_id, op_id, result_id, gone_at, 1 "
    "FROM history_attempt WHERE attempt_id = ? AND provider = ? "
    "AND kind = 'instance' AND status = 'confirmed' AND label = ?"
)
_RESULT: Final = (
    "SELECT attempt_id, op_id, result_id, gone_at, 0 FROM attempt "
    "WHERE provider = ? AND kind = 'instance' AND result_id = ? "
    "AND status = 'confirmed' ORDER BY created_at DESC, attempt_id"
)


def attempt_of(label: str) -> str:
    """Return the attempt ID a tool label ends in, the key in both tables.

    Only a lookup of the complete label shows that the attempt made it.
    """
    return label.rpartition("_")[2]


def labelled(db: sqlite3.Connection, provider: str, label: str) -> Made | None:
    """Find the confirmed instance attempt with exactly this complete label."""
    key = (attempt_of(label), provider, label)
    row = db.execute(_LABELLED, (*key, *key)).fetchone()
    return None if row is None else Made(*row)


def resulted(db: sqlite3.Connection, provider: str, native_id: str) -> Made | None:
    """Find the newest live attempt for this ID; archived attempts are not asked."""
    row = db.execute(_RESULT, (provider, native_id)).fetchone()
    return None if row is None else Made(*row)
