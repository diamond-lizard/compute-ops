#!/usr/bin/env python3
# Settle what was recorded about an instance that adoption records again.
"""Its rentals stop cleaning up automatically; a mark of absence ends with it."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.candidates import released_candidates
from compute_ops.core.state.cleanup_end import end_cleanup
from compute_ops.core.state.kept_volume_deletes import cancel_deletes
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sightings import record_sighting
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.resources import Target

_PENDING: Final = (
    "SELECT 1 FROM deletion WHERE provider = ? AND kind = 'instance' "
    "AND native_id = ? AND outcome = 'pending' AND retired_at IS NULL "
    "AND resolved_at IS NULL"
)
# By the ID it confirmed, or by the complete label: the attempt's primary key.
_RENTALS: Final = (
    "SELECT op_id FROM attempt WHERE provider = ?1 AND kind = 'instance' "
    "AND result_id = ?2 AND status = 'confirmed' UNION "
    "SELECT op_id FROM attempt WHERE attempt_id = ?3 AND provider = ?1 "
    "AND kind = 'instance' AND label = ?4 AND status IN ('confirmed', 'released')"
)
# A released attempt already archived has nothing left to clean up.
_OPERATION: Final = "SELECT op_id FROM attempt WHERE attempt_id = ?"
_VOLUMES: Final = (
    "SELECT result_id FROM attempt WHERE op_id = ? AND kind = 'volume' "
    "AND status = 'confirmed' AND gone_at IS NULL"
)


def require_no_delete(db: sqlite3.Connection, instance: ResourceId) -> None:
    """Refuse while a deletion of this instance is pending; adoption cancels none."""
    key = (instance.provider, instance.native_id)
    if db.execute(_PENDING, key).fetchone() is None:
        return
    name = f"{instance.provider}:{instance.native_id}"
    message = (
        f"A deletion of instance {name} is still pending, so it cannot be kept. "
        f"`destroy-instance {name}` finishes that deletion and destroys the instance"
    )
    raise StateError(message)


def _rentals(db: sqlite3.Connection, target: Target) -> tuple[str, ...]:
    """Name the rentals this instance belongs to, by ID, label or candidate ID."""
    ref, label = target.identity, target.label
    key = (ref.provider, ref.native_id, label.rpartition("_")[2], label)
    found = {row[0] for row in db.execute(_RENTALS, key)}
    held = released_candidates(db, ref.provider, "instance", ref.native_id)
    found.update(
        row[0]
        for release in held
        for row in db.execute(_OPERATION, (release.attempt_id,))
    )
    return tuple(sorted(found))


def kept_volumes(db: sqlite3.Connection, target: Target) -> tuple[ResourceId, ...]:
    """Name the new volumes of this instance's rentals which are not gone."""
    return tuple(
        ResourceId(target.identity.provider, row[0])
        for op_id in _rentals(db, target)
        for row in db.execute(_VOLUMES, (op_id,))
    )


def end_cleanups(db: sqlite3.Connection, target: Target, at: int) -> None:
    """Keep what this instance's rentals made: nothing more is sent to delete it."""
    # First, so a delete the rental never sent is settled rather than disclosed.
    cancel_deletes(db, kept_volumes(db, target), at)
    for op_id in _rentals(db, target):
        end_cleanup(db, op_id, at)


def listed_again(db: sqlite3.Connection, target: Target, at: int) -> None:
    """Record an adopted instance as seen and no longer gone, with its rentals over.

    A deletion which found it gone keeps its outcome, tries and times. Volumes
    have none of this to settle.
    """
    if target.kind is not ResourceKind.INSTANCE:
        return
    end_cleanups(db, target, at)
    record_sighting(db, target.identity, target.kind, at)
    db.execute(
        "UPDATE deletion SET resolved_at = ? WHERE provider = ? "
        "AND kind = 'instance' AND native_id = ? AND outcome = 'gone' "
        "AND resolved_at IS NULL",
        (at, target.identity.provider, target.identity.native_id),
    )
