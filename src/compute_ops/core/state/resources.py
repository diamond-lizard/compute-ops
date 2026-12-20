#!/usr/bin/env python3
# Query and insert local resource records inside the caller's state transaction.
"""Management is not evidence of a live resource, readiness or current trust."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_allocation import allocate_slot
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.state.values import checked_integer, require_enum, resource_key
from compute_ops.providers.base.identity import ResourceId, ResourceKind, nonempty_text

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_slots import PinInventory


class Provenance(StrEnum):
    """Reason a resource was recorded, distinct from its current provider label."""

    RENTAL = "rental"
    RECOVERED = "recovered"
    MANUAL = "manual"
    RESTORED = "restored"


@dataclass(frozen=True, slots=True)
class Target:
    """Provider-qualified resource and original management label."""

    identity: ResourceId
    kind: ResourceKind
    label: str

    def __post_init__(self) -> None:
        """Validate the kind and require an observable label."""
        require_enum(self.kind, ResourceKind)
        nonempty_text(self.label, "resource label")


@dataclass(frozen=True, slots=True)
class Observation:
    """Verified live identity, recording time and fresh filesystem evidence."""

    target: Target
    at: int
    pins: PinInventory | None = None


@dataclass(frozen=True, slots=True)
class Resource:
    """The attempt links to accepted terms; manual records have no such link."""

    target: Target
    provenance: Provenance
    recorded_at: int
    attempt_id: str | None
    slot: int | None


def recorded(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind
) -> Resource | None:
    """Look up one exact key without creating a pin slot or consulting history."""
    row = db.execute(
        "SELECT label, provenance, recorded_at, attempt_id, slot FROM resource "
        "WHERE provider = ? AND kind = ? AND native_id = ?",
        resource_key(identity, kind),
    ).fetchone()
    if row is None:
        return None
    target = Target(identity, kind, row[0])
    return Resource(target, Provenance(row[1]), row[2], row[3], row[4])


def insert_resource(
    db: sqlite3.Connection,
    observation: Observation,
    provenance: Provenance,
    attempt_id: str | None,
) -> Resource:
    """Insert a new record and, for an instance only, acquire its own slot."""
    target, at, pins = observation.target, observation.at, observation.pins
    checked_integer(at)
    if recorded(db, target.identity, target.kind) is not None:
        message = "Resource already recorded; reconcile the existing record"
        raise ResourceConflictError(message)
    slot: int | None = None
    if target.kind is ResourceKind.INSTANCE:
        slot = allocate_slot(db, target.identity, pins, at)
    key = resource_key(target.identity, target.kind)
    db.execute(
        "INSERT INTO resource (provider, kind, native_id, label, provenance, "
        "recorded_at, attempt_id, slot) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (*key, target.label, provenance.value, at, attempt_id, slot),
    )
    return Resource(target, provenance, at, attempt_id, slot)
