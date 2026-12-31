#!/usr/bin/env python3
# Imported for a volume preview: recorded instances which a rental attached it to.
"""Attempts are read by ID, result or unique label; history is never scanned."""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.identity import ResourceId

_RECORDS: Final = (
    "SELECT native_id, label, attempt_id FROM resource "
    "WHERE provider = ? AND kind = 'instance' ORDER BY native_id"
)
_OWN: Final = (
    "SELECT attempt_id FROM attempt WHERE provider = ?1 AND kind = 'instance' "
    "AND result_id = ?2 UNION "
    "SELECT attempt_id FROM attempt WHERE provider = ?1 AND kind = 'instance' "
    "AND label = ?3 UNION "
    "SELECT attempt_id FROM history_attempt WHERE provider = ?1 "
    "AND kind = 'instance' AND label = ?3"
)
_LINKED: Final = tuple(
    f"SELECT 1 FROM {kept}attempt a JOIN {kept}instance_terms t "  # noqa: S608
    "ON t.attempt_id = a.attempt_id WHERE a.attempt_id = ?1 AND a.provider = ?2 "
    "AND (a.result_id = ?3 OR a.label = ?4) AND t.attached_volume_id = ?5"
    for kept in ("", "history_")
)


def attached_records(db: sqlite3.Connection, volume: ResourceId) -> tuple[str, ...]:
    """Name each recorded instance which a past or current attempt linked to it.

    An attempt belongs to a record by its creation, its ID or its complete label,
    so an instance kept by adoption is found as well.
    """
    found = []
    provider = volume.provider
    for native, label, own in db.execute(_RECORDS, (provider,)).fetchall():
        attempts = {own}
        attempts.update(r[0] for r in db.execute(_OWN, (provider, native, label)))
        keys = (
            (attempt, provider, native, label, volume.native_id)
            for attempt in attempts
            if attempt is not None
        )
        if any(db.execute(q, key).fetchone() for key in keys for q in _LINKED):
            found.append(native)
    return tuple(found)
