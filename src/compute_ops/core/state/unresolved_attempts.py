#!/usr/bin/env python3
# Find creation attempts whose dispatch outcome is still unknown.
"""Blocking attempts span every bound provider and both resource kinds."""

from typing import TYPE_CHECKING, Final

from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

# Shared with callers that stream the rows and must keep a prefix on failure.
UNRESOLVED: Final = (
    "SELECT attempt_id FROM attempt WHERE status IN ('unconfirmed', 'unclear') "
    "ORDER BY created_at, attempt_id"
)


_BY_KIND: Final = (
    "SELECT attempt_id, kind FROM attempt WHERE status IN ('unconfirmed', 'unclear') "
    "ORDER BY created_at, attempt_id"
)


def unresolved_creations(
    db: sqlite3.Connection,
) -> tuple[tuple[str, ResourceKind], ...]:
    """Name each blocking attempt with the kind of resource it asked for."""
    rows = db.execute(_BY_KIND)
    return tuple((str(row[0]), ResourceKind(row[1])) for row in rows)


def unresolved(db: sqlite3.Connection) -> tuple[str, ...]:
    """Find blocking attempts across all bound providers and both resource kinds."""
    return tuple(row[0] for row in db.execute(UNRESOLVED))
