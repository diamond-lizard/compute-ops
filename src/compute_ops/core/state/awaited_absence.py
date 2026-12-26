#!/usr/bin/env python3
# Imported wherever an acknowledged instance delete waits for a listing.
"""Only a listing without the instance confirms an acknowledged delete."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.unseen_instances import UnseenInstance

# An unresolved instance deletion which the provider acknowledged.
_AWAITED: Final = (
    "SELECT 1 FROM deletion d JOIN delete_try t USING (delete_id) "
    "WHERE d.provider = ? AND d.kind = ? AND d.native_id = ? "
    "AND d.resolved_at IS NULL AND t.reason_code = 'deleted'"
)


def awaits_absence(db: sqlite3.Connection, check: TargetCheck) -> bool:
    """Say whether an acknowledged instance delete waits for a listing without it."""
    if check.kind is not ResourceKind.INSTANCE:
        return False
    return db.execute(_AWAITED, check.key).fetchone() is not None


def settles_unseen(
    db: sqlite3.Connection, unseen: UnseenInstance, *, sighted: bool
) -> bool:
    """Say whether a complete listing without a never shown instance settles it.

    Only its acknowledged delete does, under a key which ``sighted`` says sees
    every instance, and only while its record fits its host-key slot.
    """
    check = TargetCheck(unseen.instance, ResourceKind.INSTANCE, Presence.ABSENT)
    return sighted and not unseen.misfit and awaits_absence(db, check)
