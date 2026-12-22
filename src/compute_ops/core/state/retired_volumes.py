#!/usr/bin/env python3
# Find recorded fresh volumes left behind by a rental whose cleanup was retired.
"""A volume held by a ready, recorded instance is in use, not left over."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.readiness import readiness
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3

_ROWS: Final = (
    "SELECT s.provider, s.native_id, (SELECT i.attempt_id FROM attempt i "
    "JOIN resource x ON x.attempt_id = i.attempt_id WHERE i.op_id = a.op_id "
    "AND i.kind = 'instance' AND i.status = 'confirmed' AND i.gone_at IS NULL) "
    "FROM resource s JOIN attempt a ON a.attempt_id = s.attempt_id "
    "JOIN rental r ON r.op_id = a.op_id "
    "WHERE a.kind = 'volume' AND r.volume_cleanup = 'retired'"
)


def retired_fresh_volumes(db: sqlite3.Connection) -> frozenset[ResourceId]:
    """Name each recorded volume that no automatic cleanup will ever remove."""
    rows = db.execute(_ROWS).fetchall()
    return frozenset(
        ResourceId(provider, native)
        for provider, native, holder in rows
        if holder is None or not readiness(db, holder).ready
    )
