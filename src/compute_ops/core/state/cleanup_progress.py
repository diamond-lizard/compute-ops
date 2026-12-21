#!/usr/bin/env python3
# Advance linked obligations in the same transaction as the evidence change.
"""Keep an unresolved creation distinct from the end of automatic cleanup."""

from typing import TYPE_CHECKING

from compute_ops.core.state.cleanup_state import Cleanup, cleanup_state
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3


def _volume_policy(work: Cleanup) -> str:
    if work.volume_policy in ("none", "retired", "settled"):
        return work.volume_policy
    if not work.volume or work.volume.gone or work.volume.exhausted:
        return "settled"
    return "required" if work.volume.identity else "conditional"


def _stage(work: Cleanup, volume_policy: str) -> tuple[str, str]:
    if work.first is ResourceKind.INSTANCE:
        if work.instance and work.instance.exhausted:
            return "cleanup_instance", "failed"
        return "cleanup_instance", "unresolved"
    if volume_policy == "required":
        return "cleanup_volume", "unresolved"
    if work.uncertain:
        return "lookup", "unresolved"
    return "completion", "failed"


def advance_failure(db: sqlite3.Connection, work: Cleanup, at: int) -> None:
    """Derive the next stage without creating a new target or renewing a budget."""
    checked_integer(at)
    volume_policy = _volume_policy(work)
    stage, disposition = _stage(work, volume_policy)
    needs_cleanup = stage in ("cleanup_instance", "cleanup_volume")
    policy = "required" if needs_cleanup else "settled"
    db.execute(
        "UPDATE rental SET cleanup_policy = ?, volume_cleanup = ?, "
        "retry_attempt_id = NULL WHERE op_id = ? AND (cleanup_policy <> ? "
        "OR volume_cleanup <> ? OR retry_attempt_id IS NOT NULL)",
        (policy, volume_policy, work.op_id, policy, volume_policy),
    )
    db.execute(
        "UPDATE operation SET stage = ?, disposition = ?, changed_at = ?, "
        "ended_at = ? WHERE op_id = ? AND (stage <> ? OR disposition <> ?)",
        (
            stage,
            disposition,
            at,
            at if disposition == "failed" else None,
            work.op_id,
            stage,
            disposition,
        ),
    )


def advance_cleanup(db: sqlite3.Connection, op_id: str, at: int) -> None:
    """Refresh failed rentals only; explicit, restored and successful work is inert."""
    current = db.execute(
        "SELECT 1 FROM rental JOIN operation USING (op_id) "
        "JOIN installation ON origin_installation = installation_id "
        "WHERE op_id = ? AND cleanup_policy = 'required' AND retained_at IS NULL",
        (op_id,),
    ).fetchone()
    if current:
        advance_failure(db, cleanup_state(db, op_id), at)


def delete_outcomes(
    db: sqlite3.Connection, op_id: str
) -> dict[ResourceKind, tuple[str, str | None]]:
    """Report each kind's newest deletion outcome and its last try's reply."""
    rows = db.execute(
        "SELECT kind, outcome, (SELECT reason_code FROM delete_try t "
        "WHERE t.delete_id = d.delete_id ORDER BY ordinal DESC LIMIT 1) "
        "FROM deletion d WHERE op_id = ? ORDER BY authorized_at, delete_id",
        (op_id,),
    )
    return {ResourceKind(kind): (outcome, reason) for kind, outcome, reason in rows}
