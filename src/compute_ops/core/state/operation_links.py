#!/usr/bin/env python3
# Decide which linked execution a settlement must also hold and whether it continues.
"""A result may touch only its own operation and one linked cleanup rental."""

from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.operation_effects import Affected


def additional(current: str | None, work: Affected) -> str | None:
    """Return the linked operation to lock besides the executing one, if any."""
    same_rental = work.primary is None and work.linked == current
    if work.primary != current and not same_rental:
        message = "Result does not belong to the executing operation"
        raise StateError(message)
    return work.linked if work.linked != current else None


def cleanup_pending(db: sqlite3.Connection, linked: str | None) -> bool:
    """Whether the linked operation is still waiting to clean up its resources."""
    row = db.execute(
        "SELECT 1 FROM operation WHERE op_id = ? AND disposition = 'unresolved' "
        "AND stage IN ('cleanup_instance','cleanup_volume') AND ended_at IS NULL",
        (linked,),
    ).fetchone()
    return row is not None
