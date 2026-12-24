#!/usr/bin/env python3
# Imported by returned instance detection and adoption: what says an instance left.
"""Direct lookups only: by primary key, by operation or in operational tables."""

from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.returned_attempts import Made


class Past(StrEnum):
    """What state recorded about an instance that must no longer be listed."""

    GONE = "gone"
    DELETED = "deleted"
    FORGOTTEN = "forgotten"
    REMOVED = "removed"  # record removed; deleted or forgotten is not known
    RELEASED = "released"


_MARKER: Final = (
    "SELECT changed_at FROM deletion WHERE provider = ? AND kind = 'instance' "
    "AND native_id = ? AND outcome = 'gone' AND resolved_at IS NULL "
    "ORDER BY changed_at DESC"
)
# A mark of absence which was settled says nothing about how the instance left.
_LIVE_END: Final = (
    "SELECT outcome, changed_at FROM deletion WHERE provider = ? "
    "AND kind = 'instance' AND native_id = ? "
    "AND outcome IN ('deleted', 'gone', 'forgotten') "
    "AND (outcome <> 'gone' OR resolved_at IS NULL) "
    "ORDER BY changed_at DESC, delete_id"
)
_ARCHIVED_END: Final = (
    "SELECT outcome, changed_at FROM history_deletion WHERE op_id = ? "
    "AND kind = 'instance' AND provider = ? AND native_id = ? "
    "AND outcome IN ('deleted', 'gone', 'forgotten') "
    "AND (outcome <> 'gone' OR resolved_at IS NULL)"
)


def record_gone(db: sqlite3.Connection, record: Resource) -> int | None:
    """Return when a still recorded instance was recorded as gone, if it was.

    Its own creation says so, or a deletion which found it gone still stands.
    """
    if record.attempt_id is not None:
        row = db.execute(
            "SELECT gone_at FROM attempt WHERE attempt_id = ?", (record.attempt_id,)
        ).fetchone()
        if row is not None and row[0] is not None:
            return int(row[0])
    ref = record.target.identity
    marker = db.execute(_MARKER, (ref.provider, ref.native_id)).fetchone()
    return None if marker is None else int(marker[0])


def destroyed_here(
    db: sqlite3.Connection, provider: str, native_id: str
) -> tuple[Past, int] | None:
    """Return how a destruction not yet archived left this instance, and when."""
    row = db.execute(_LIVE_END, (provider, native_id)).fetchone()
    return None if row is None else (Past(row[0]), int(row[1]))


def ending(
    db: sqlite3.Connection, provider: str, native_id: str, made: Made | None
) -> tuple[Past, int | None]:
    """Say how an instance without a record left this state, and when if known."""
    if (live := destroyed_here(db, provider, native_id)) is not None:
        return live
    if made is not None:
        key = (made.op_id, provider, native_id)
        if (row := db.execute(_ARCHIVED_END, key).fetchone()) is not None:
            return Past(row[0]), int(row[1])
    if made is None:
        return Past.REMOVED, None
    # Only forgetting removes the record of an instance never recorded as gone.
    if made.gone_at is None:
        return Past.FORGOTTEN, None
    return Past.REMOVED, made.gone_at
