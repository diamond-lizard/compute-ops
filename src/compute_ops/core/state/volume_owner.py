#!/usr/bin/env python3
# Imported by volume deletion: the instance a rental made its fresh volume for.
"""An instance recorded as gone or not recorded, or a released attempt's one."""

from typing import TYPE_CHECKING, Final, NamedTuple

from compute_ops.core.state.candidates import owned_elsewhere
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3

# While the instance is recorded and not gone, the instance-first order applies.
_MADE_FOR: Final = (
    "SELECT i.result_id, i.label, r.cleanup_policy IN ('eligible', 'required') "
    "OR r.volume_cleanup IN ('conditional', 'required'), i.status, "
    "i.attempt_id, i.candidate_id "
    "FROM attempt v JOIN rental r ON r.op_id = v.op_id "
    "JOIN attempt i ON i.op_id = v.op_id AND i.kind = 'instance' "
    "AND i.status IN ('confirmed', 'released') "
    "WHERE v.provider = ? AND v.kind = 'volume' AND v.result_id = ? "
    "AND v.status = 'confirmed' AND (i.gone_at IS NOT NULL OR NOT EXISTS "
    "(SELECT 1 FROM resource s WHERE s.attempt_id = i.attempt_id))"
)


_UNRECORDED_ACKED: Final = (
    "SELECT 1 FROM deletion d JOIN delete_try t USING (delete_id) "
    "WHERE d.provider = ? AND d.kind = 'instance' AND d.resolved_at IS NULL "
    "AND t.reason_code = 'deleted' AND NOT EXISTS (SELECT 1 FROM resource s "
    "WHERE s.provider = d.provider AND s.kind = d.kind "
    "AND s.native_id = d.native_id)"
)


def unrecorded_acknowledged(db: sqlite3.Connection, provider: str) -> bool:
    """Say whether an acknowledged delete of an instance not on record waits."""
    return db.execute(_UNRECORDED_ACKED, (provider,)).fetchone() is not None


class MadeFor(NamedTuple):
    """The rental's instance, its label and whether cleanup is still unsettled.

    ``instance`` is None where no ID of a released attempt's instance counts.
    """

    instance: ResourceId | None
    label: str
    unsettled: bool


def made_for(db: sqlite3.Connection, volume: ResourceId) -> MadeFor | None:
    """Return the instance this fresh volume was made for, once let go of.

    A released attempt's unproven candidate ID counts only while cleanup is
    unsettled: dismissing it settles the cleanup.
    """
    row = db.execute(_MADE_FOR, (volume.provider, volume.native_id)).fetchone()
    if row is None:
        return None
    native, label, unsettled, status, attempt_id, candidate = row
    if status == "released" and unsettled:
        taken = (volume.provider, "instance", candidate)
        native = None if owned_elsewhere(db, attempt_id, *taken) else candidate
    ref = None if native is None else ResourceId(volume.provider, native)
    return MadeFor(ref, label, bool(unsettled))
