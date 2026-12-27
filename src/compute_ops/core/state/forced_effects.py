#!/usr/bin/env python3
# Imported by forced forgetting: what a discard ends besides removing records.
"""Read with the records, shown in the question and compared after the answer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.instance_found import Records

_MARKERS: Final = (
    "SELECT delete_id, op_id, native_id FROM deletion WHERE provider = ? "
    "AND kind = 'instance' AND native_id = ? AND resolved_at IS NULL"
)
_PENDING: Final = (
    "SELECT a.op_id, r.cleanup_policy IN ('eligible', 'required') "
    "FROM attempt a JOIN rental r USING (op_id) WHERE a.attempt_id = ? "
    "AND (r.cleanup_policy IN ('eligible', 'required') "
    "OR r.volume_cleanup IN ('conditional', 'required'))"
)
# Those which ending the cleanup retires.
_VOLUMES: Final = (
    "SELECT native_id FROM deletion WHERE op_id = ? AND kind = 'volume' "
    "AND outcome = 'pending' AND retired_at IS NULL AND resolved_at IS NULL "
    "ORDER BY native_id"
)


@dataclass(frozen=True, slots=True)
class Effects:
    """What goes with a discard.

    ``markers`` are the open instance deletions closed, ``volumes`` the pending
    volume deletions retired. ``ends`` says the rental's automatic cleanup ends.
    """

    markers: tuple[tuple[str, str, str], ...]
    volumes: tuple[str, ...]
    ends: bool


def effects(db: sqlite3.Connection, records: Records) -> Effects:
    """Read what discarding these records would close and end."""
    markers = tuple(
        (str(row[0]), str(row[1]), str(row[2]))
        for native in sorted(records.closing)
        for row in db.execute(_MARKERS, (records.provider, native))
    )
    target = records.target
    attempt = None if target is None else target.attempt_id
    row = db.execute(_PENDING, (attempt,)).fetchone()
    if row is None:
        return Effects(markers, (), ends=False)
    op_id, retires = row
    volumes = db.execute(_VOLUMES, (op_id,)).fetchall() if retires else []
    found = tuple(str(volume[0]) for volume in volumes)
    return Effects(markers, found, ends=True)
