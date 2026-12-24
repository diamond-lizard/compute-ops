#!/usr/bin/env python3
# Imported by deletion intent and accounting: what a send to a target requires.
"""Consent and dispatch need a listed target, or one a delete goes to unlisted."""

from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import note_listed, sends_first
from compute_ops.core.state.unseen_instances import unseen_instance, unseen_instances
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.providers.base.identity import ResourceId

# An unresolved instance deletion which the provider acknowledged.
_AWAITED = (
    "SELECT 1 FROM deletion d JOIN delete_try t USING (delete_id) "
    "WHERE d.provider = ? AND d.kind = ? AND d.native_id = ? "
    "AND d.resolved_at IS NULL AND t.reason_code = 'deleted'"
)


def may_send(db: sqlite3.Connection, check: TargetCheck) -> bool:
    """Say whether consent covers a send: listed, or an unlisted unseen instance."""
    if check.presence is Presence.LIVE:
        return True
    unseen = unseen_instance(db, check.identity, check.kind)
    return check.presence is Presence.ABSENT and unseen is not None


def require_consent(
    db: sqlite3.Connection, check: TargetCheck, *, confirmed: bool
) -> None:
    """Refuse an unconfirmed deletion, or one with no target to send to."""
    if confirmed is not True or not may_send(db, check):
        message = "Explicit confirmation and a verified live target are required"
        raise StateError(message)


def require_unclaimed(db: sqlite3.Connection, volume: ResourceId) -> None:
    """Keep a pending unseen instance's own volume, even after a restore."""
    for item in unseen_instances(db):
        if item.fresh_volume == volume:
            message = f"The provider has never shown {item}, so its volume is kept"
            raise StateError(message)


def admit_dispatch(
    db: sqlite3.Connection, intent: Deletion, check: TargetCheck, at: int
) -> None:
    """Let a charge go ahead, recording the sighting of a listed target."""
    if check.presence is Presence.LIVE:
        note_listed(db, check, at)
    elif check.presence is Presence.UNKNOWN or not sends_first(
        db, intent.identity, intent.kind
    ):
        message = "Recheck the live target before dispatch"
        raise StateError(message)


def acknowledged(db: sqlite3.Connection, delete_id: str) -> bool:
    """Say whether an acknowledgement ended this deletion's sends."""
    row = db.execute(
        "SELECT 1 FROM delete_try WHERE delete_id = ? AND reason_code = 'deleted'",
        (delete_id,),
    ).fetchone()
    return row is not None


def awaits_absence(db: sqlite3.Connection, check: TargetCheck) -> bool:
    """Say whether an acknowledged instance delete waits for a listing without it."""
    if check.kind is not ResourceKind.INSTANCE:
        return False
    return db.execute(_AWAITED, check.key).fetchone() is not None
