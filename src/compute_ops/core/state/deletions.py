#!/usr/bin/env python3
# Persist and inspect target-specific authority independently of local ownership.
"""An operation can have only one budget per target kind."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import (
    DeleteBudget,
    DeleteOutcome,
    TargetCheck,
)
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import Stamp
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3


@dataclass(frozen=True, slots=True)
class Deletion:
    """Persisted authority, consumption and disposition for one target."""

    delete_id: str
    op_id: str
    identity: ResourceId
    kind: ResourceKind
    budget: DeleteBudget
    issued: Stamp
    authorized_at: int
    outcome: DeleteOutcome
    retired_at: int | None
    resolved_at: int | None
    spent: int
    in_flight: bool
    acknowledged: bool = False

    @property
    def remaining(self) -> int:
        """Include in-flight tries in the spent count even after interruption."""
        return self.budget.max_tries - self.spent

    def require_pending(self) -> None:
        """Refuse further dispatches after settlement, exhaustion or retirement."""
        if (
            self.outcome is not DeleteOutcome.PENDING
            or self.retired_at is not None
            or self.resolved_at is not None
        ):
            message = "Deletion is no longer pending"
            raise StateError(message)

    def check_target(self, check: TargetCheck) -> None:
        """Never use inventory evidence about a different resource."""
        if self.identity != check.identity or self.kind is not check.kind:
            message = "Inventory does not match the authorized deletion target"
            raise StateError(message)


def deletion(db: sqlite3.Connection, delete_id: str) -> Deletion:
    """Return a current operational instruction including its remaining budget."""
    row = db.execute(
        "SELECT op_id, provider, native_id, kind, max_tries, wait_s, "
        "authorization_installation, authorized_revision, authorized_at, "
        "d.outcome, retired_at, resolved_at, count(t.ordinal), "
        "max(t.outcome = 'in_flight'), max(t.reason_code = 'deleted') "
        "FROM deletion d LEFT JOIN delete_try t USING (delete_id) "
        "WHERE d.delete_id = ? GROUP BY d.delete_id",
        (delete_id,),
    ).fetchone()
    if row is None:
        message = "Unknown operational deletion"
        raise StateError(message)
    return Deletion(
        delete_id,
        row[0],
        ResourceId(row[1], row[2]),
        ResourceKind(row[3]),
        DeleteBudget(row[4], row[5]),
        Stamp(row[6], row[7]),
        row[8],
        DeleteOutcome(row[9]),
        row[10],
        row[11],
        row[12],
        *map(bool, row[13:]),
    )


def pending_for(db: sqlite3.Connection, check: TargetCheck) -> Deletion | None:
    """Find the current instruction by qualified identity, never by a bare ID."""
    row = db.execute(
        "SELECT delete_id FROM deletion WHERE provider = ? AND kind = ? "
        "AND native_id = ? AND outcome = 'pending' "
        "AND retired_at IS NULL AND resolved_at IS NULL",
        check.key,
    ).fetchone()
    return None if row is None else deletion(db, row[0])
