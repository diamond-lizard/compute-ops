#!/usr/bin/env python3
# Imported by forced forgetting: discard one instance's records in one write.
"""Its attempt, ID and label stay; only the caller's listing can say gone."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.cleanup_end import end_cleanup
from compute_ops.core.state.delete_markers import close_marker
from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.core.state.removal import queue_disposal

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.forced_effects import Effects
    from compute_ops.core.state.instance_found import Records

# Only an operation of this installation can have a lock to take.
_REOPENABLE: Final = (
    "SELECT a.op_id FROM attempt a JOIN rental r USING (op_id) "
    "JOIN operation o ON o.op_id = a.op_id "
    "JOIN installation ON origin_installation = installation_id "
    "WHERE a.attempt_id = ? AND r.cleanup_policy IN ('eligible', 'required')"
)


def cleaning_operation(db: sqlite3.Connection, records: Records) -> str | None:
    """Return the operation whose pending cleanup the discard ends, if any."""
    if records.target is None:
        return None
    row = db.execute(_REOPENABLE, (records.target.attempt_id,)).fetchone()
    return None if row is None else str(row[0])


def discard(
    db: sqlite3.Connection,
    records: Records,
    going: Effects,
    at: int,
    *,
    gone: bool,
) -> None:
    """Remove the instance record, queue its host keys and end what was pending.

    ``gone`` records the attempt's instance as gone. The rental's automatic
    cleanup ends, borrowed attempt or not, and nothing more is sent to delete its
    volume: forgetting never authorises that.
    """
    target = records.target
    if target is not None:
        db.execute(
            "DELETE FROM resource WHERE provider = ? AND kind = 'instance' "
            "AND native_id = ?",
            (target.provider, target.native_id),
        )
    for key in records.keys:
        if key.state == "active":
            queue_disposal(db, key.slot)
    for delete_id, op_id, _ in going.markers:
        close_marker(db, delete_id, op_id, DeleteOutcome.FORGOTTEN, at)
    if target is None or target.made_by is None:
        return
    if gone:
        db.execute(
            "UPDATE attempt SET gone_at = ?, changed_at = ? WHERE attempt_id = ? "
            "AND status = 'confirmed' AND gone_at IS NULL",
            (at, at, target.attempt_id),
        )
    op_id = db.execute(
        "SELECT op_id FROM attempt WHERE attempt_id = ?", (target.attempt_id,)
    ).fetchone()[0]
    end_cleanup(db, op_id, at)
