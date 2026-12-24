#!/usr/bin/env python3
# Release an attempt whose candidate the operator dismissed, keeping its volume.
"""The release and the end of automatic volume cleanup commit together."""

from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_progress import Action, Resolution
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.providers.base.verified_account import VerifiedAccount


def fresh_volume(root: Path, attempt_id: str) -> tuple[ResourceId, bool] | None:
    """Name the new volume of an instance attempt that is not recorded as gone.

    The flag says an earlier delete request for it may still take effect.
    """
    with installation(root) as tree, snapshot(tree) as db:
        row = db.execute(
            "SELECT v.provider, v.result_id, EXISTS (SELECT 1 FROM deletion d "
            "JOIN delete_try t USING (delete_id) WHERE d.provider = v.provider "
            "AND d.kind = 'volume' AND d.native_id = v.result_id "
            "AND t.effect_resolved_at IS NULL) FROM instance_terms i "
            "JOIN attempt v ON v.attempt_id = i.fresh_attempt_id "
            "WHERE i.attempt_id = ? AND v.status = 'confirmed' AND v.gone_at IS NULL",
            (attempt_id,),
        ).fetchone()
    return None if row is None else (ResourceId(row[0], row[1]), bool(row[2]))


def _keep_volume(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Withdraw the volume cleanup that the release would otherwise leave due."""
    kept = db.execute(
        "UPDATE rental SET cleanup_policy = 'settled', volume_cleanup = 'settled' "
        "WHERE op_id = ? AND cleanup_policy = 'required' "
        "AND volume_cleanup = 'required'",
        (op_id,),
    )
    if kept.rowcount:
        db.execute(
            "UPDATE operation SET stage = 'completion', disposition = 'failed', "
            "changed_at = ?, ended_at = ? WHERE op_id = ?",
            (at, at, op_id),
        )
        # The ended rental cannot resume its delete; an explicit one must start.
        db.execute(
            "UPDATE deletion SET retired_at = ?, changed_at = ? WHERE op_id = ? "
            "AND kind = 'volume' AND outcome = 'pending' "
            "AND retired_at IS NULL AND resolved_at IS NULL",
            (at, at, op_id),
        )


def release_dismissed(
    owner: WriterLock, proof: VerifiedAccount, attempt: Attempt, at: int
) -> None:
    """Persist the release as a settlement; the candidate stays on the attempt only."""
    kind = attempt.quote.kind
    answer = Settlement(
        attempt.attempt_id,
        kind,
        attempt.label,
        negative=True,
        decision=ReleaseReason.SETTLEMENT,
        dismissed=True,
    )
    with installation(owner.root, owner) as tree:
        with snapshot(tree) as db:
            decision = Decision(stamp(db), proof, at)
            recovering = pending_recovery(db) is not None
        audit = Resolution(
            action=Action.RELEASE,
            kind=kind,
            attempt_id=attempt.attempt_id,
            op_id=attempt.op_id,
            at=at,
        )
        with write(tree, decision, audit if recovering else None) as db:
            release_attempt(db, proof, answer, at)
            _keep_volume(db, attempt.op_id, at)
