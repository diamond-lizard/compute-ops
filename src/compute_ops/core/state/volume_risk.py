#!/usr/bin/env python3
# Consult the same operational evidence at selection and dispatch.
"""One unresolved deletion effect is enough to make a volume unsafe to reuse."""

from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.providers.base.identity import ResourceId


def require_reusable(
    db: sqlite3.Connection,
    volume: ResourceId,
    *,
    rental_id: str | None = None,
) -> None:
    """Reject pending cleanup and possible deletes across all operations.

    Only the provisioning rental can attach its own conditional fresh storage,
    while creating the instance or waiting to retry a rate-limited instance.
    Live compatibility, placement and occupancy are separate provider checks.
    """
    key = (volume.provider, volume.native_id)
    risk = db.execute(
        "SELECT 1 FROM deletion d WHERE d.provider = ? AND d.kind = 'volume' "
        "AND d.native_id = ? AND ((d.outcome = 'pending' AND d.retired_at IS NULL "
        "AND d.resolved_at IS NULL) OR EXISTS (SELECT 1 FROM delete_try t "
        "WHERE t.delete_id = d.delete_id AND t.effect_resolved_at IS NULL)) LIMIT 1",
        key,
    ).fetchone()
    if risk:
        message = "Volume deletion is pending or may still take effect"
        raise StateError(message)
    protected = db.execute(
        "SELECT 1 FROM attempt a JOIN rental r USING (op_id) "
        "JOIN operation o USING (op_id) WHERE a.provider = ? AND a.kind = 'volume' "
        "AND a.result_id = ? AND a.status = 'confirmed' "
        "AND r.volume_cleanup IN ('conditional', 'required') "
        "AND NOT (a.op_id IS ? AND r.volume_cleanup = 'conditional' "
        "AND r.cleanup_policy = 'eligible' AND o.disposition = 'open' "
        "AND (o.stage = 'instance_create' OR (o.stage = 'retry_wait' AND EXISTS "
        "(SELECT 1 FROM attempt w WHERE w.attempt_id = r.retry_attempt_id "
        "AND w.op_id = r.op_id AND w.kind = 'instance' "
        "AND w.status = 'abandoned' AND w.outcome_code = 'rate_limit')))) LIMIT 1",
        (*key, rental_id),
    ).fetchone()
    if protected:
        message = "Volume reserved for a rental or its cleanup"
        raise StateError(message)
