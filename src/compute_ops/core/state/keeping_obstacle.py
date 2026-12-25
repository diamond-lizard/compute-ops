#!/usr/bin/env python3
# Imported by unrecorded detection and wording: would adopt refuse this instance?
"""Read only; the answer only decides which next steps a message offers."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.instance_names import qualified
from compute_ops.core.state.adoption_past import require_no_delete
from compute_ops.core.state.adoption_unresolved import replaced_records
from compute_ops.core.state.obstacle_types import Obstacle, Why
from compute_ops.core.state.resources import Target, recorded
from compute_ops.core.state.returned_history import record_gone
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.slot_agreement import records_disagree
from compute_ops.core.state.unresolved_links import unresolved_for
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.providers.base.identity import ResourceId

_INSTANCE: Final = ResourceKind.INSTANCE
_BEARERS: Final = (
    "SELECT native_id FROM resource WHERE provider = ? AND kind = 'instance' "
    "AND label = ? AND native_id <> ? ORDER BY native_id"
)


def _bearers(
    db: sqlite3.Connection, ref: ResourceId, label: str
) -> tuple[ResourceId, ...]:
    """Name the other recorded instances which keep adoption from this label."""
    try:
        replaced_records(db, Target(ref, _INSTANCE, label))
    except StateError:
        key = (ref.provider, label, ref.native_id)
        others = (type(ref)(ref.provider, n) for (n,) in db.execute(_BEARERS, key))
        return tuple(
            other
            for other in others
            if (record := recorded(db, other, _INSTANCE)) is not None
            and record_gone(db, record) is None
        )
    return ()


def _shared(
    db: sqlite3.Connection,
    ref: ResourceId,
    label: str,
    listed: tuple[tuple[ResourceId, str | None], ...],
) -> Obstacle | None:
    """Find what else holds the label: an unlisted record first, then a listed one."""
    bearers = _bearers(db, ref, label)
    shown = frozenset(other for other, _ in listed)
    for other in bearers:
        if other not in shown:
            return Obstacle(Why.RECORDED, qualified(other))
    for other, name in listed:
        if other != ref and name == label:
            return Obstacle(Why.LISTED, qualified(other))
    if bearers:
        return Obstacle(Why.RELABELLED, qualified(bearers[0]))
    return None


def keeping_obstacle(
    db: sqlite3.Connection,
    ref: ResourceId,
    label: str | None,
    listed: Iterable[tuple[ResourceId, str | None]],
) -> Obstacle | None:
    """Apply adoption's own refusals for the label it would be kept with."""
    if records_disagree(db, ref):
        return Obstacle(Why.DAMAGED)
    if label is not None:
        found = _shared(db, ref, label, tuple(listed))
        if found is not None:
            return found
    if attempts := unresolved_for(db, ref, _INSTANCE, label):
        return Obstacle(Why.ATTEMPT, attempts[0].attempt_id)
    try:
        require_no_delete(db, ref)
    except StateError:
        return Obstacle(Why.DELETING)
    return None
