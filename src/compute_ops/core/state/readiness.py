#!/usr/bin/env python3
# Read provisioning evidence separately from mutable endpoint and pin records.
"""Reconstruct the precise attachment and evidence that startup promised."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3


@dataclass(frozen=True, slots=True)
class Readiness:
    """Historical facts for one confirmed instance, not a new probe request."""

    attempt_id: str
    op_id: str
    instance: ResourceId
    volume: ResourceId | None
    mount_path: str | None
    required: MountLevel | None
    endpoint: str | None
    ssh_at: int | None
    pin_at: int | None
    fingerprint: str | None
    mount_at: int | None
    achieved: MountLevel | None
    evidence_revision: int | None
    completed_at: int | None
    gone_at: int | None = None

    @property
    def ready(self) -> bool:
        """Return whether the durable facts suffice even before final bookkeeping."""
        if self.ssh_at is None or self.pin_at is None:
            return False
        if self.volume is None:
            return self.required is None and self.mount_path is None
        return (
            self.mount_at is not None
            and self.mount_path is not None
            and self.required is not None
            and self.achieved in (self.required, MountLevel.EXACT)
        )


def readiness(db: sqlite3.Connection, attempt_id: str) -> Readiness:
    """Read the original terms and persisted facts, even after resource removal."""
    row = db.execute(
        "SELECT a.op_id, a.provider, a.result_id, t.attached_volume_id, "
        "r.mount_path, r.required_level, s.bootstrap_endpoint, s.ssh_at, "
        "s.pin_confirmed_at, s.bootstrap_fingerprint, s.mount_at, s.achieved_level, "
        "s.evidence_revision, s.completed_at, a.gone_at FROM readiness s "
        "JOIN instance_terms t USING (attempt_id) JOIN attempt a USING (attempt_id) "
        "JOIN rental r ON r.op_id = a.op_id "
        "WHERE a.attempt_id = ? AND a.status = 'confirmed'",
        (attempt_id,),
    ).fetchone()
    if row is None:
        message = "No readiness evidence for this confirmed instance attempt"
        raise StateError(message)
    return Readiness(
        attempt_id=attempt_id,
        op_id=row[0],
        instance=ResourceId(row[1], row[2]),
        volume=ResourceId(row[1], row[3]) if row[3] is not None else None,
        mount_path=row[4],
        required=MountLevel(row[5]) if row[5] is not None else None,
        endpoint=row[6],
        ssh_at=row[7],
        pin_at=row[8],
        fingerprint=row[9],
        mount_at=row[10],
        achieved=MountLevel(row[11]) if row[11] is not None else None,
        evidence_revision=row[12],
        completed_at=row[13],
        gone_at=row[14],
    )


def require_stage(db: sqlite3.Connection, facts: Readiness, stage: str) -> None:
    """Refuse startup work after removal, cleanup, retention or replacement."""
    active = db.execute(
        "SELECT 1 FROM operation o JOIN rental r USING (op_id) "
        "JOIN installation i ON o.origin_installation = i.installation_id "
        "JOIN resource s ON s.provider = o.provider AND s.attempt_id = ? "
        "WHERE o.op_id = ? AND o.disposition = 'open' AND o.stage = ? "
        "AND r.cleanup_policy = 'eligible' AND s.provenance = 'rental'",
        (facts.attempt_id, facts.op_id, stage),
    ).fetchone()
    if active is None:
        message = f"Rental is not eligible for the {stage} stage"
        raise StateError(message)
