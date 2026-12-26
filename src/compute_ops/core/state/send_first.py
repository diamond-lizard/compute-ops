#!/usr/bin/env python3
# Imported wherever a delete may go to an instance that no listing shows.
"""A delete goes out before absence may settle; unseen, it must be acknowledged."""

from typing import TYPE_CHECKING

from compute_ops.core.state.awaited_absence import settles_unseen
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.installation import installation
from compute_ops.core.state.sightings import record_sighting
from compute_ops.core.state.unseen_instances import unseen_instance
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.providers.base.identity import ResourceId

# A failed rental's instance with tries left and no reply to any delete. A try
# with no recorded reply may never have left the process.
_OWED = (
    "SELECT 1 FROM attempt a JOIN rental r USING (op_id) WHERE a.provider = ?1 "
    "AND a.kind = 'instance' AND a.result_id = ?2 AND a.status = 'confirmed' "
    "AND a.gone_at IS NULL AND r.cleanup_policy = 'required' AND NOT EXISTS "
    "(SELECT 1 FROM deletion d JOIN delete_try t USING (delete_id) "
    "WHERE d.provider = ?1 AND d.kind = 'instance' AND d.native_id = ?2 "
    "AND t.reason_code <> 'interrupted') AND NOT EXISTS "
    "(SELECT 1 FROM deletion d WHERE d.provider = ?1 AND d.kind = 'instance' "
    "AND d.native_id = ?2 AND d.max_tries <= "
    "(SELECT COUNT(*) FROM delete_try t WHERE t.delete_id = d.delete_id))"
)


def sends_first(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind
) -> bool:
    """Say whether a delete goes to this target even though no listing shows it.

    It does for an instance never shown, and for a failed rental's instance
    until a delete for it has been answered or its tries are spent.
    """
    if kind is not ResourceKind.INSTANCE:
        return False
    if unseen_instance(db, identity, kind) is not None:
        return True
    key = (identity.provider, identity.native_id)
    return db.execute(_OWED, key).fetchone() is not None


def holds_absence(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind, *, sighted: bool
) -> bool:
    """Say whether a listing without this target may not close it yet.

    As ``sends_first``, except that it closes a never shown instance whose delete
    was acknowledged, where ``sighted`` says the key sees every instance.
    """
    if not sends_first(db, identity, kind):
        return False
    unseen = unseen_instance(db, identity, kind)
    return unseen is None or not settles_unseen(db, unseen, sighted=sighted)


def absence_settles(
    root: Path, identity: ResourceId, kind: ResourceKind, *, sighted: bool
) -> bool:
    """Say whether a listing without this target may close it."""
    with installation(root) as tree, snapshot(tree) as db:
        return not holds_absence(db, identity, kind, sighted=sighted)


def note_listed(db: sqlite3.Connection, check: TargetCheck | None, at: int) -> None:
    """Record the sighting when a read of exactly this target found it listed."""
    if check is not None and check.presence is Presence.LIVE:
        record_sighting(db, check.identity, check.kind, at)
