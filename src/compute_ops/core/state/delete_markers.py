#!/usr/bin/env python3
# Imported by deletion resolution: close one marker on conclusive evidence.
"""Original try outcomes are kept; only their unresolved effects are settled."""

from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import DeleteOutcome
from compute_ops.core.state.deletions import deletion

if TYPE_CHECKING:
    import sqlite3


def close_marker(
    db: sqlite3.Connection,
    delete_id: str,
    op_id: str,
    outcome: DeleteOutcome,
    at: int,
) -> None:
    """Settle every earlier uncertain effect, retaining the original try outcomes.

    Retired and exhausted deletions keep their outcome when the target turns out
    deleted, except one that ended on an acknowledgement and was not retired:
    that is now deleted, and its own destruction operation successful.
    """
    intent = deletion(db, delete_id)
    acked = outcome is DeleteOutcome.DELETED and intent.retired_at is None
    acked = acked and intent.acknowledged
    db.execute(
        "UPDATE delete_try SET outcome = 'uncertain', reason_code = 'interrupted', "
        "observed_at = ? WHERE delete_id = ? AND outcome = 'in_flight'",
        (at, delete_id),
    )
    db.execute(
        "UPDATE delete_try SET effect_resolved_at = ? "
        "WHERE delete_id = ? AND effect_resolved_at IS NULL",
        (at, delete_id),
    )
    gone = outcome is DeleteOutcome.GONE
    db.execute(
        "UPDATE deletion SET outcome = CASE WHEN ? = 'deleted' AND (retired_at "
        "IS NOT NULL OR outcome NOT IN ('pending', ?, ?)) THEN outcome ELSE ? END, "
        "changed_at = ?, resolved_at = ? WHERE delete_id = ?",
        (
            outcome.value,
            "exhausted" if acked else "pending",
            "gone" if acked else "pending",
            outcome.value,
            at,
            None if gone else at,
            delete_id,
        ),
    )
    disposition = "successful" if outcome is DeleteOutcome.DELETED else "failed"
    db.execute(
        "UPDATE operation SET disposition = ?, stage = 'completion', "
        "changed_at = ?, ended_at = ? WHERE op_id = ? AND purpose = 'destruction' "
        "AND disposition IN ('open', ?)",
        (disposition, at, at, op_id, "failed" if acked else "open"),
    )
