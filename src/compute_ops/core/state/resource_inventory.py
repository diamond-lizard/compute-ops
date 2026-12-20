#!/usr/bin/env python3
# List every recorded resource in a stable order, independently of its kind.
"""Qualify by provider, kind and native ID; equal IDs of two kinds stay distinct."""

from typing import TYPE_CHECKING

from compute_ops.core.state.resources import Provenance, Resource, Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3


def recorded_all(db: sqlite3.Connection) -> tuple[Resource, ...]:
    """Read all resource rows ordered by provider, kind and native ID."""
    rows = db.execute(
        "SELECT provider, kind, native_id, label, provenance, recorded_at, "
        "attempt_id, slot FROM resource ORDER BY provider, kind, native_id"
    )
    return tuple(
        Resource(
            Target(ResourceId(row[0], row[2]), ResourceKind(row[1]), row[3]),
            Provenance(row[4]),
            row[5],
            row[6],
            row[7],
        )
        for row in rows
    )
