#!/usr/bin/env python3
# Find creation attempts whose dispatch outcome is still unknown.
"""Blocking attempts span every bound provider and both resource kinds."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3


def unresolved(db: sqlite3.Connection) -> tuple[str, ...]:
    """Find blocking attempts across all bound providers and both resource kinds."""
    rows = db.execute(
        "SELECT attempt_id FROM attempt WHERE status IN ('unconfirmed', 'unclear') "
        "ORDER BY created_at, attempt_id",
    )
    return tuple(row[0] for row in rows)
