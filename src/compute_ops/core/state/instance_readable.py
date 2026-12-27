#!/usr/bin/env python3
# Imported by forgetting: can --force work with what an ID leads to?
"""A record the state cannot read is never discarded."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.instance_found import Records


def require_readable(db: sqlite3.Connection, records: Records) -> None:
    """Require the target's attempt and rental to be readable enough to discard.

    Raises ``DamagedRecordError`` otherwise.
    """
    target = records.target
    if target is None or target.attempt_id is None or target.made_by is None:
        return
    attempt = read_attempt(db, target.attempt_id)
    if attempt.quote.kind is not ResourceKind.INSTANCE:
        name = f"instance {target.provider}:{target.native_id}"
        message = f"The saved record of {name} names an attempt which is not its own"
        raise DamagedRecordError(message)
    op_id = attempt.op_id
    if db.execute("SELECT 1 FROM rental WHERE op_id = ?", (op_id,)).fetchone() is None:
        message = f"The saved record of rental {op_id} is missing"
        raise DamagedRecordError(message)


def forcible(db: sqlite3.Connection, records: Records) -> bool:
    """Say whether there is a record which --force could discard."""
    if records.target is None and not records.keys:
        return False
    try:
        require_readable(db, records)
    except DamagedRecordError:
        return False
    return True
