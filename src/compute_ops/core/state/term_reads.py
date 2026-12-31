#!/usr/bin/env python3
# Read accepted terms and attachments from current or archived creation attempts.
"""Archival moves an attempt's rows, never its meaning or its original prices."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.damaged_record import (
    DamagedRecordError,
    UnreadableRecordError,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.term_rows import instance_from_row, volume_from_row
from compute_ops.core.state.terms import Quote
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.terms import InstanceTerms, VolumeTerms

_VOLUME: Final = (
    "SELECT requested_gb, price_per_gb_month, quoted_hourly, machine_id, "
    "named_id FROM volume_terms WHERE attempt_id = ? UNION ALL "
    "SELECT requested_gb, price_per_gb_month, quoted_hourly, machine_id, "
    "named_id FROM history_volume_terms WHERE attempt_id = ?"
)
_INSTANCE: Final = (
    "SELECT disk_gb, hourly_rate, inbound_mode, inbound_rate, inbound_unit, "
    "outbound_mode, outbound_rate, outbound_unit FROM instance_terms "
    "WHERE attempt_id = ? UNION ALL SELECT disk_gb, hourly_rate, inbound_mode, "
    "inbound_rate, inbound_unit, outbound_mode, outbound_rate, outbound_unit "
    "FROM history_instance_terms WHERE attempt_id = ?"
)
_OFFER: Final = (
    "SELECT handle, currency, kind FROM attempt WHERE attempt_id = ? "
    "UNION ALL SELECT handle, currency, kind FROM history_attempt "
    "WHERE attempt_id = ?"
)
_ATTACHED: Final = (
    "SELECT a.provider, t.attached_volume_id FROM attempt a "
    "JOIN instance_terms t ON t.attempt_id = a.attempt_id WHERE a.attempt_id = ? "
    "UNION ALL SELECT a.provider, t.attached_volume_id FROM history_attempt a "
    "JOIN history_instance_terms t ON t.attempt_id = a.attempt_id "
    "WHERE a.attempt_id = ?"
)


def read_terms(
    db: sqlite3.Connection,
    attempt_id: str,
    kind: ResourceKind,
) -> InstanceTerms | VolumeTerms:
    """Reconstruct the original quote or fail closed on missing evidence."""
    key = (attempt_id, attempt_id)
    volume = kind is ResourceKind.VOLUME
    row = db.execute(_VOLUME if volume else _INSTANCE, key).fetchone()
    if row is None:
        message = "Missing accepted terms for creation attempt"
        raise DamagedRecordError(message)
    try:
        return volume_from_row(row) if volume else instance_from_row(row)
    except (ValueError, TypeError) as error:
        message = f"The accepted terms of creation attempt {attempt_id} cannot be read"
        raise UnreadableRecordError(message) from error


def accepted_terms(db: sqlite3.Connection, resource: Resource) -> Quote | None:
    """Return the creating attempt's accepted quote, whether current or archived.

    None means only that the resource has no creation attempt (manual record).
    A resource whose attempt or terms are missing or of another kind is refused.
    """
    attempt_id = resource.attempt_id
    if attempt_id is None:
        return None
    row = db.execute(_OFFER, (attempt_id, attempt_id)).fetchone()
    if row is None or row[2] != resource.target.kind.value:
        message = "Missing accepted terms for creation attempt"
        raise DamagedRecordError(message)
    terms = read_terms(db, attempt_id, resource.target.kind)
    return Quote(row[0], row[1], terms)


def attached_volume(db: sqlite3.Connection, attempt_id: str) -> ResourceId | None:
    """Return the volume the instance attempt's durable terms attached, if any."""
    row = db.execute(_ATTACHED, (attempt_id, attempt_id)).fetchone()
    if row is None:
        message = "Unknown instance creation attempt"
        raise StateError(message)
    return None if row[1] is None else ResourceId(row[0], row[1])
