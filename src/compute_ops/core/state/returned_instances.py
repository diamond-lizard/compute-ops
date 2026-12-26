#!/usr/bin/env python3
# Find the listed instances that this state recorded as gone, or let go of.
"""Nothing is written: a returned instance is named until it is destroyed or kept."""

from typing import TYPE_CHECKING

from compute_ops.core.state.awaited_absence import awaits_absence
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.returned_evidence import of_record, of_unrecorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterable

    from compute_ops.core.state.returned_value import Returned
    from compute_ops.providers.base.identity import ResourceId

_INSTANCE = ResourceKind.INSTANCE
_RELEASED = (
    "SELECT 1 FROM attempt_release WHERE provider = ? AND kind = 'instance' LIMIT 1"
)


def returned_instances(
    db: sqlite3.Connection,
    provider: str,
    listed: Iterable[tuple[ResourceId, str | None]],
) -> tuple[Returned, ...]:
    """Name each listed instance of the bound account which state let go of.

    The caller supplies a complete listing of that provider. An acknowledged
    deletion still being confirmed is left to the charge acknowledgement.
    """
    found: list[Returned] = []
    for ref, label in listed:
        check = TargetCheck(ref, _INSTANCE, Presence.LIVE)
        if ref.provider != provider or awaits_absence(db, check):
            continue
        record = recorded(db, ref, _INSTANCE)
        item = (
            of_unrecorded(db, ref, label)
            if record is None
            else of_record(db, record, label)
        )
        if item is not None:
            found.append(item)
    return tuple(found)


def has_released(db: sqlite3.Connection, provider: str) -> bool:
    """Say whether any released instance attempt could still turn up."""
    return db.execute(_RELEASED, (provider,)).fetchone() is not None
