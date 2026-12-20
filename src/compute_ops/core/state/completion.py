#!/usr/bin/env python3
# Persist attachment verification before marking a rental successful.
"""Complete a rental from durable evidence, never from a new recovery probe."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.readiness import readiness, require_stage
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.values import checked_integer, require_enum

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class MountEvidence:
    """Verified attachment and decoded guest path for one precise target."""

    instance: ResourceId
    volume: ResourceId
    path: str
    level: MountLevel


def record_mount(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    attempt_id: str,
    evidence: MountEvidence,
    at: int,
) -> None:
    """Reject mismatched, incomplete or downgraded attachment evidence."""
    facts = readiness(db, attempt_id)
    authorize(db, proof, facts.instance.provider)
    require_enum(evidence.level, MountLevel)
    if (
        facts.instance != evidence.instance
        or facts.volume != evidence.volume
        or facts.mount_path != evidence.path
        or facts.required is None
        or evidence.level not in (facts.required, MountLevel.EXACT)
    ):
        message = "Mount evidence does not satisfy the accepted attachment"
        raise StateError(message)
    if facts.achieved is evidence.level:
        return
    require_stage(db, facts, "mount")
    db.execute(
        "UPDATE readiness SET mount_at = ?, achieved_level = ?, "
        "evidence_revision = ? WHERE attempt_id = ?",
        (checked_integer(at), evidence.level.value, stamp(db).revision, attempt_id),
    )
    db.execute(
        "UPDATE operation SET stage = 'completion', changed_at = ? WHERE op_id = ?",
        (at, facts.op_id),
    )


def complete_rental(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    attempt_id: str,
    at: int,
) -> None:
    """Finish local bookkeeping only after all promised facts have committed."""
    facts = readiness(db, attempt_id)
    authorize(db, proof, facts.instance.provider)
    if facts.completed_at is not None:
        return
    if (
        not facts.ready
        or facts.evidence_revision is None
        or facts.evidence_revision >= stamp(db).revision
    ):
        message = "Incomplete or uncommitted readiness evidence"
        raise StateError(message)
    require_stage(db, facts, "completion")
    db.execute(
        "UPDATE readiness SET completed_at = ? WHERE attempt_id = ?",
        (checked_integer(at), attempt_id),
    )
    db.execute(
        "UPDATE rental SET cleanup_policy = 'settled', volume_cleanup = "
        "CASE WHEN attachment = 'fresh' THEN 'settled' ELSE volume_cleanup END "
        "WHERE op_id = ?",
        (facts.op_id,),
    )
    db.execute(
        "UPDATE operation SET disposition = 'successful', changed_at = ?, "
        "ended_at = ? WHERE op_id = ?",
        (at, at, facts.op_id),
    )
