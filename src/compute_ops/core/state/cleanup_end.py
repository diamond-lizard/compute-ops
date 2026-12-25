#!/usr/bin/env python3
# Imported by forgetting and adoption: end a rental's automatic cleanup for good.
"""Its volume is kept and billing until the operator destroys it explicitly."""

from typing import TYPE_CHECKING

from compute_ops.core.state.damaged_record import DamagedRecordError

if TYPE_CHECKING:
    import sqlite3


def end_cleanup(db: sqlite3.Connection, op_id: str, at: int) -> bool:
    """Settle the rental in the caller's transaction, recording nothing as gone.

    A volume delete which the cleanup left pending is retired, so an explicit
    one can start. Return whether the rental still had work pending.
    """
    row = db.execute(
        "SELECT cleanup_policy FROM rental WHERE op_id = ?", (op_id,)
    ).fetchone()
    if row is None:
        message = f"The saved record of rental {op_id} is missing"
        raise DamagedRecordError(message)
    pending = row[0] in ("eligible", "required")
    db.execute(
        "UPDATE rental SET cleanup_policy = CASE cleanup_policy WHEN 'retired' "
        "THEN 'retired' ELSE 'settled' END, volume_cleanup = CASE WHEN "
        "volume_cleanup IN ('conditional', 'required') THEN 'settled' "
        "ELSE volume_cleanup END, retry_attempt_id = NULL WHERE op_id = ?",
        (op_id,),
    )
    if pending:
        db.execute(
            "UPDATE operation SET stage = 'completion', disposition = 'failed', "
            "changed_at = ?, ended_at = ? WHERE op_id = ?",
            (at, at, op_id),
        )
        db.execute(
            "UPDATE deletion SET retired_at = ?, changed_at = ? WHERE op_id = ? "
            "AND kind = 'volume' AND outcome = 'pending' "
            "AND retired_at IS NULL AND resolved_at IS NULL",
            (at, at, op_id),
        )
    return pending
