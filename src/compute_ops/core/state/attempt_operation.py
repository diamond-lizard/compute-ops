#!/usr/bin/env python3
# Imported by attempt settlement: read the operation an attempt belongs to.
"""Every attempt has one; a missing row is damage, not an unfinished operation."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.damaged_record import DamagedRecordError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.attempts import Attempt

_OPERATION: Final = (
    "SELECT origin_installation, ended_at FROM operation WHERE op_id = ?"
)


def operation_of(
    db: sqlite3.Connection, attempt: Attempt
) -> tuple[str | None, int | None]:
    """Return where the attempt's operation began and when it ended, if it did.

    Only reads. Raises ``DamagedRecordError`` if the operation has no record.
    """
    row = db.execute(_OPERATION, (attempt.op_id,)).fetchone()
    if row is None:
        name = f"rental attempt {attempt.attempt_id}"
        message = f"The saved record of the operation of {name} is missing"
        raise DamagedRecordError(message)
    return row[0], row[1]
