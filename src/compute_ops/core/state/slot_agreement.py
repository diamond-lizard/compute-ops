#!/usr/bin/env python3
# Imported by preview, removal and adoption: check the records naming an instance.
"""An instance whose saved records disagree is refused before anything relies on it."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

# Instance records whose host-key slot or rental attempt names something else.
_SLOT_MISFIT: Final = (
    "(p.slot IS NULL OR r.kind <> 'instance' OR r.provider <> p.provider "
    "OR r.native_id <> p.instance_id)"
)
_MADE_MISFIT: Final = (
    "(r.attempt_id IS NOT NULL AND (a.attempt_id IS NULL "
    "OR a.provider <> r.provider OR a.result_id IS NOT r.native_id))"
)
_DISAGREEING: Final = (
    f"SELECT r.provider, r.native_id, p.provider, p.instance_id, a.provider, "  # noqa: S608
    f"a.result_id, {_SLOT_MISFIT} FROM resource r "
    "LEFT JOIN pin_slot p ON p.slot = r.slot "
    "LEFT JOIN attempt a ON a.attempt_id = r.attempt_id "
    f"WHERE r.slot IS NOT NULL AND ({_SLOT_MISFIT} OR {_MADE_MISFIT})"
)
_OF_ONE: Final = _DISAGREEING + (
    " AND ((r.provider = ?1 AND r.native_id = ?2) "
    "OR (p.provider = ?1 AND p.instance_id = ?2) "
    "OR (a.provider = ?1 AND a.result_id = ?2))"
)
_OWN: Final = (
    "SELECT 1 FROM pin_slot WHERE slot = ? AND provider = ? AND instance_id = ? "
    "AND state = 'active'"
)


def _misfit(
    identity: ResourceId, other: str = "host key record", found: str = ""
) -> DamagedRecordError:
    name = f"instance {identity.provider}:{identity.native_id}"
    message = f"The saved record of {name} and its {other} do not fit together"
    return DamagedRecordError(message + found)


def records_disagree(db: sqlite3.Connection, identity: ResourceId) -> bool:
    """Say whether records which name this instance disagree with one another."""
    key = (identity.provider, identity.native_id)
    return db.execute(_OF_ONE, key).fetchone() is not None


def misfit_instances(db: sqlite3.Connection) -> frozenset[ResourceId]:
    """Name every instance which a set of disagreeing records names."""
    return frozenset(
        ResourceId(provider, native)
        for row in db.execute(_DISAGREEING)
        for provider, native in (row[0:2], row[2:4], row[4:6])
        if provider is not None and native is not None
    )


def _which(identity: ResourceId, rows: list[tuple[str, ...]]) -> str:
    """Name the disagreeing instance records, unless one has the ID asked about."""
    found = sorted({f"{row[0]}:{row[1]}" for row in rows})
    if f"{identity.provider}:{identity.native_id}" in found:
        return ""
    return f" (instance record {', '.join(found)})"


def require_matching_record(
    db: sqlite3.Connection, identity: ResourceId, kind: ResourceKind
) -> None:
    """Require every record which names an instance to agree about it.

    Only reads. Raises ``DamagedRecordError`` if an instance record, its host-key
    slot and its rental attempt name different providers or IDs, naming that
    record where its ID is another. A volume has no slot, so it always passes.
    """
    if kind is not ResourceKind.INSTANCE:
        return
    key = (identity.provider, identity.native_id)
    rows = db.execute(_OF_ONE, key).fetchall()
    if rows:
        other = "host key record" if any(r[6] for r in rows) else "rental attempt"
        raise _misfit(identity, other, _which(identity, rows))


def require_own_slot(db: sqlite3.Connection, identity: ResourceId, slot: int) -> None:
    """Require ``slot``, as the instance's record names it, to be its active own.

    Only reads. Raises ``DamagedRecordError`` if no active slot of exactly this
    instance has that number.
    """
    key = (slot, identity.provider, identity.native_id)
    if db.execute(_OWN, key).fetchone() is None:
        raise _misfit(identity)
