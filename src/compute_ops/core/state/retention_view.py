#!/usr/bin/env python3
# Read which recorded resources an operator kept, and what history never finished.
"""Retention never completes readiness: the absent evidence stays listed as absent."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.recovery_checks import readiness_gaps
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3

# The marker belongs to the rental's one confirmed instance attempt, never to a
# volume of the same rental, so it is scoped to the exact recorded instance.
_QUERY = (
    "SELECT provider, kind, native_id, attempt_id, restored, marker FROM ("
    "SELECT s.provider, s.kind, s.native_id, s.attempt_id, "
    "s.provenance = 'restored' AS restored, "
    "CASE WHEN s.kind = 'instance' AND a.kind = 'instance' "
    "AND a.status = 'confirmed' AND a.result_id = s.native_id "
    "THEN r.retained_at END AS marker "
    "FROM resource s JOIN attempt a ON a.attempt_id = s.attempt_id "
    "AND a.provider = s.provider JOIN rental r ON r.op_id = a.op_id) "
    "WHERE restored OR marker IS NOT NULL ORDER BY provider, kind, native_id"
)


@dataclass(frozen=True, slots=True)
class Retained:
    """A recorded resource kept by explicit decision, with its original links.

    ``restored`` says the record settled a matching historical attempt;
    ``retained_at`` is the instance's explicit retention time, if it has one;
    ``gaps`` names historical readiness evidence that is still absent.
    """

    ref: ResourceId
    kind: ResourceKind
    attempt_id: str
    restored: bool
    retained_at: int | None
    gaps: tuple[str, ...]


def retained(db: sqlite3.Connection) -> tuple[Retained, ...]:
    """Read every restored match and every retained instance, in a stable order."""
    rows = db.execute(_QUERY).fetchall()
    return tuple(
        Retained(
            ResourceId(provider, native),
            ResourceKind(kind),
            attempt,
            bool(restored),
            marker,
            () if marker is None else readiness_gaps(db, attempt),
        )
        for provider, kind, native, attempt, restored, marker in rows
    )
