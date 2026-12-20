#!/usr/bin/env python3
# Find the one current rental a verified absence may reopen for cleanup.
"""Only a linked, unretained rental with a cleanup duty can inherit a result."""

from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck


def origin(db: sqlite3.Connection, target: TargetCheck) -> str | None:
    """Return the originating operation of an absent target, if still linked."""
    if target.presence is not Presence.ABSENT:
        return None
    row = db.execute(
        "SELECT a.op_id FROM resource s JOIN attempt a USING (attempt_id) "
        "JOIN rental r ON r.op_id = a.op_id JOIN operation o ON o.op_id = a.op_id "
        "JOIN installation ON origin_installation = installation_id "
        "WHERE s.provider = ? AND s.kind = ? AND s.native_id = ? "
        "AND a.gone_at IS NULL AND r.retained_at IS NULL "
        "AND r.cleanup_policy IN ('eligible','required')",
        target.key,
    ).fetchone()
    return str(row[0]) if row else None
