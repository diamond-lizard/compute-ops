#!/usr/bin/env python3
# Record the first provider read that returned an instance this state created.
"""Only a read of that exact instance on the verified account is evidence."""

from typing import TYPE_CHECKING

from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.identity import ResourceId


def has_sighting(db: sqlite3.Connection, attempt_id: str) -> bool:
    """Say whether a provider read has returned this attempt's instance."""
    query = "SELECT 1 FROM instance_sighting WHERE attempt_id = ?"
    return db.execute(query, (attempt_id,)).fetchone() is not None


def record_sighting(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind, at: int
) -> None:
    """Keep the first time the confirmed attempt's instance was seen.

    The caller owns the transaction and has read exactly ``identity`` from the
    provider after the create was sent. Volumes, manual records and unconfirmed
    attempts have nothing to record.
    """
    if kind is not ResourceKind.INSTANCE:
        return
    db.execute(
        "INSERT INTO instance_sighting (attempt_id, seen_at) "
        "SELECT attempt_id, ? FROM attempt WHERE provider = ? "
        "AND kind = 'instance' AND result_id = ? AND status = 'confirmed' "
        "ON CONFLICT (attempt_id) DO NOTHING",
        (checked_integer(at), identity.provider, identity.native_id),
    )
