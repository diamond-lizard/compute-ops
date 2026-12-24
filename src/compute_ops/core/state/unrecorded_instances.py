#!/usr/bin/env python3
# Imported by rental checks and reports: tool instances with no current record.
"""A restore or lost state can remove a record, so a complete tool label is enough."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.adoption_unresolved import require_complete_label
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unlisted_sends import awaits_absence
from compute_ops.core.state.unresolved_links import unresolved_for
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Mapping

    from compute_ops.providers.base.identity import ResourceId

_INSTANCE: Final = ResourceKind.INSTANCE
_ALL_UNRESOLVED: Final = (
    "SELECT attempt_id FROM attempt WHERE kind = 'instance' "
    "AND status IN ('unconfirmed', 'unclear') ORDER BY created_at, attempt_id"
)


def complete(label: str | None, prefix: str) -> bool:
    """Say whether this is a complete tool label, as adoption requires one."""
    if label is None:
        return False
    try:
        require_complete_label(label, prefix)
    except StateError:
        return False
    return True


def is_unrecorded(
    db: sqlite3.Connection, ref: ResourceId, label: str | None, prefix: str
) -> bool:
    """Say whether nothing more specific than its label speaks for this instance.

    A current record, an unresolved attempt with its label or candidate ID, and
    an acknowledged deletion still being confirmed each keep their own rule.
    """
    if label is None or not complete(label, prefix):
        return False
    if recorded(db, ref, _INSTANCE) is not None:
        return False
    check = TargetCheck(ref, _INSTANCE, Presence.LIVE)
    if awaits_absence(db, check):
        return False
    return not unresolved_for(db, ref, _INSTANCE, label)


def unrecorded_instances(
    db: sqlite3.Connection,
    provider: str,
    listed: Mapping[ResourceId, str | None],
    prefix: str,
) -> tuple[tuple[ResourceId, str], ...]:
    """Name each listed instance of the bound account which only its label knows."""
    return tuple(
        (ref, label)
        for ref, label in listed.items()
        if label is not None
        and ref.provider == provider
        and is_unrecorded(db, ref, label, prefix)
    )


def was_restored(db: sqlite3.Connection) -> bool:
    """Say whether this state was ever restored from a backup."""
    return db.execute("SELECT 1 FROM restoration LIMIT 1").fetchone() is not None


def unresolved_instances(db: sqlite3.Connection) -> tuple[str, ...]:
    """Name each instance attempt which ``forget --rental-attempt`` could release."""
    return tuple(str(row[0]) for row in db.execute(_ALL_UNRESOLVED))
