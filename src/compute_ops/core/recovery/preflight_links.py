#!/usr/bin/env python3
# Read the storage an instance attempt was linked to, with any fresh attempt.
"""The link is exact durable evidence; any unreadable part fails the whole link."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.recovery.preflight_types import VolumeAttachment, VolumeLink
from compute_ops.core.state.attempts import Attempt, read_attempt
from compute_ops.core.state.damaged_price import require_priced
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId, ResourceKind, nonempty_text

if TYPE_CHECKING:
    import sqlite3

_LINK: Final = (
    "SELECT r.attachment, r.existing_volume_id, t.attached_volume_id, "
    "t.fresh_attempt_id FROM attempt a JOIN rental r ON r.op_id = a.op_id "
    "LEFT JOIN instance_terms t ON t.attempt_id = a.attempt_id "
    "WHERE a.attempt_id = ?"
)


def _fresh(db: sqlite3.Connection, attempt_id: object) -> Attempt | None:
    if attempt_id is None:
        return None
    found = read_attempt(db, nonempty_text(attempt_id, "attempt ID"))
    require_priced(found.quote, found.attempt_id)
    return found


def read_link(db: sqlite3.Connection, attempt: Attempt) -> VolumeLink | None:
    """Read an instance attempt's storage link; None for no storage or a volume.

    A failure reading the fresh attempt propagates, so the create that needs the
    link becomes an unreadable blocker instead of a link that lacks its attempt.
    """
    if attempt.quote.kind is not ResourceKind.INSTANCE:
        return None
    row = db.execute(_LINK, (attempt.attempt_id,)).fetchone()
    if row is None:
        message = "Missing rental for creation attempt"
        raise StateError(message)
    if row[0] == "none":
        return None
    known = row[1] if row[0] == "existing" else row[2]
    volume = None if known is None else ResourceId(attempt.provider, known)
    fresh = _fresh(db, row[3])
    return VolumeLink(mode=VolumeAttachment(row[0]), volume=volume, fresh=fresh)
