#!/usr/bin/env python3
# Check that a failed instance has no cleanup left before a retry-or-quit release.
"""A fresh volume must be proven gone; exhaustion or refusal is not proof."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.attempts import Attempt


def require_choice(db: sqlite3.Connection, attempt: Attempt) -> None:
    """Retry or quit applies only to this installation's failed instance, cleaned up."""
    ready = db.execute(
        "SELECT 1 FROM rental JOIN operation USING (op_id) "
        "JOIN installation ON origin_installation = installation_id "
        "WHERE op_id = ? AND retained_at IS NULL AND cleanup_policy <> 'retired' "
        "AND volume_cleanup IN ('none', 'settled', 'retired')",
        (attempt.op_id,),
    ).fetchone()
    if (
        not ready
        or attempt.status is not AttemptStatus.UNCLEAR
        or attempt.quote.kind is not ResourceKind.INSTANCE
    ):
        message = "Retry or quit requires an unclear instance with no pending cleanup"
        raise StateError(message)

    # Exhaustion stops automatic cleanup; it does not disprove an occupant.
    # A refusal resolves that try's effect, not the volume's disappearance.
    in_use = db.execute(
        "SELECT 1 FROM instance_terms i "
        "JOIN attempt v ON v.attempt_id = i.fresh_attempt_id "
        "JOIN deletion d ON d.provider = v.provider AND d.kind = 'volume' "
        "AND d.native_id = v.result_id JOIN delete_try t USING (delete_id) "
        "WHERE i.attempt_id = ? AND v.gone_at IS NULL AND d.resolved_at IS NULL "
        "AND t.reason_code = 'in_use' LIMIT 1",
        (attempt.attempt_id,),
    ).fetchone()
    if in_use:
        message = "Volume reported in use; investigate before manual settlement"
        raise StateError(message)

    # Only the original fresh volume's own disappearance ends its cleanup.
    kept = db.execute(
        "SELECT 1 FROM instance_terms i "
        "JOIN attempt v ON v.attempt_id = i.fresh_attempt_id "
        "WHERE i.attempt_id = ? AND v.gone_at IS NULL LIMIT 1",
        (attempt.attempt_id,),
    ).fetchone()
    if kept:
        message = "The fresh volume is not confirmed gone; finish its cleanup first"
        raise StateError(message)
