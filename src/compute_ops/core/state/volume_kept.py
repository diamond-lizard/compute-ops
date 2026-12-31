#!/usr/bin/env python3
# Imported where a rental stops deleting its fresh volume: record that it is kept.
"""A kept volume is settled for cleanup: only an explicit destroy deletes it."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3


def retire_volume_delete(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Retire a volume delete left pending, so an explicit one can start."""
    db.execute(
        "UPDATE deletion SET retired_at = ?, changed_at = ? WHERE op_id = ? "
        "AND kind = 'volume' AND outcome = 'pending' "
        "AND retired_at IS NULL AND resolved_at IS NULL",
        (at, at, op_id),
    )


def instance_released(db: sqlite3.Connection, op_id: str) -> bool:
    """Say whether the rental's instance attempt was released, its fate unknown."""
    row = db.execute(
        "SELECT 1 FROM attempt WHERE op_id = ? AND kind = 'instance' "
        "AND status = 'released'",
        (op_id,),
    ).fetchone()
    return row is not None


def keep_volume(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Settle the rental's fresh volume alone, in the caller's transaction.

    A rental which only attached a volume, or whose volume is already settled,
    is left as it is. The instance's cleanup is untouched.
    """
    changed = db.execute(
        "UPDATE rental SET volume_cleanup = 'settled' WHERE op_id = ? "
        "AND attachment = 'fresh' AND volume_cleanup IN ('conditional', 'required')",
        (op_id,),
    ).rowcount
    if changed:
        retire_volume_delete(db, op_id, at)
