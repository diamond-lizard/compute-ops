#!/usr/bin/env python3
# Imported by adoption: cancel unfinished deletions of the volumes being kept.
"""Tries and outcomes stay recorded; only the remaining authority ends."""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.providers.base.identity import ResourceId

# The last column says whether a charged try may still take effect.
_PENDING: Final = (
    "SELECT d.delete_id, d.op_id, EXISTS (SELECT 1 FROM delete_try t "
    "WHERE t.delete_id = d.delete_id AND t.effect_resolved_at IS NULL) "
    "FROM deletion d WHERE d.provider = ? AND d.kind = 'volume' "
    "AND d.native_id = ? AND d.outcome = 'pending' AND d.retired_at IS NULL "
    "AND d.resolved_at IS NULL"
)


def pending_deletes(
    db: sqlite3.Connection, volumes: Iterable[ResourceId]
) -> tuple[tuple[ResourceId, bool], ...]:
    """Name each volume with an unfinished deletion, and whether it may yet act."""
    return tuple(
        (volume, bool(row[2]))
        for volume in volumes
        for row in db.execute(_PENDING, (volume.provider, volume.native_id))
    )


def cancel_deletes(
    db: sqlite3.Connection, volumes: Iterable[ResourceId], at: int
) -> None:
    """Retire those deletions and end their destruction operations.

    One with nothing left that could take effect is settled as well, so it is
    never shown as a charge to acknowledge. One with an unresolved try stays
    disclosed until the volume is seen to be gone.
    """
    for volume in volumes:
        key = (volume.provider, volume.native_id)
        for delete_id, op_id, uncertain in db.execute(_PENDING, key).fetchall():
            settled = None if uncertain else at
            db.execute(
                "UPDATE deletion SET retired_at = ?, resolved_at = ?, "
                "changed_at = ? WHERE delete_id = ?",
                (at, settled, at, delete_id),
            )
            db.execute(
                "UPDATE operation SET stage = 'completion', disposition = 'failed', "
                "changed_at = ?, ended_at = ? WHERE op_id = ? "
                "AND purpose = 'destruction' AND disposition IN ('open', 'unresolved')",
                (at, at, op_id),
            )
