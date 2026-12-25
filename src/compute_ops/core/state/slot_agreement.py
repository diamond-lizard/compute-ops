#!/usr/bin/env python3
# Imported by preview, removal and adoption: check a record against its pin slot.
"""An instance whose saved records disagree is refused before anything relies on it."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

_DISAGREEING: Final = (
    "SELECT p.provider, p.instance_id FROM pin_slot p "
    "JOIN resource r ON r.slot = p.slot WHERE p.state = 'active' "
    "AND (r.provider <> p.provider OR r.kind <> 'instance' "
    "OR r.native_id <> p.instance_id)"
)
_OF_ONE: Final = _DISAGREEING + " AND p.provider = ? AND p.instance_id = ?"
_OWN: Final = (
    "SELECT 1 FROM pin_slot WHERE slot = ? AND provider = ? AND instance_id = ? "
    "AND state = 'active'"
)


def _misfit(identity: ResourceId) -> DamagedRecordError:
    name = f"instance {identity.provider}:{identity.native_id}"
    message = f"The saved record of {name} and its host key record do not fit together"
    return DamagedRecordError(message)


def records_disagree(db: sqlite3.Connection, identity: ResourceId) -> bool:
    """Say whether the record holding this instance's slot names something else."""
    key = (identity.provider, identity.native_id)
    return db.execute(_OF_ONE, key).fetchone() is not None


def misfit_instances(db: sqlite3.Connection) -> frozenset[ResourceId]:
    """Name every instance whose saved record and host-key slot disagree."""
    return frozenset(ResourceId(*row) for row in db.execute(_DISAGREEING))


def require_matching_record(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind
) -> None:
    """Require the record holding an instance's host-key slot to name that instance.

    Only reads. Raises ``DamagedRecordError`` if it names another provider, kind
    or ID. A volume has no slot, so it always passes.
    """
    if kind is ResourceKind.INSTANCE and records_disagree(db, identity):
        raise _misfit(identity)


def require_own_slot(db: sqlite3.Connection, identity: ResourceId, slot: int) -> None:
    """Require ``slot``, as the instance's record names it, to be its active own.

    Only reads. Raises ``DamagedRecordError`` if no active slot of exactly this
    instance has that number.
    """
    key = (slot, identity.provider, identity.native_id)
    if db.execute(_OWN, key).fetchone() is None:
        raise _misfit(identity)
