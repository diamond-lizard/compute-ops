#!/usr/bin/env python3
# Select terminal operations using only the live inventory.
"""Archive complete operations by relevance, never by age or failed liveness probes."""

from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    import sqlite3

# Keep the predicate shared between discovery and rechecking under the writer lock.
ELIGIBLE_OPERATIONS: Final = """CREATE VIEW archive_candidates AS
SELECT o.op_id FROM operation o
WHERE o.disposition IN ('successful', 'failed', 'retired') AND o.ended_at IS NOT NULL
AND NOT EXISTS (SELECT 1 FROM pending_recovery)
AND NOT EXISTS (
    SELECT 1 FROM rental r WHERE r.op_id = o.op_id AND (
        r.cleanup_policy NOT IN ('settled', 'retired') OR
        r.volume_cleanup IN ('conditional', 'required') OR
        r.retry_attempt_id IS NOT NULL
    )
)
AND NOT EXISTS (
    SELECT 1 FROM attempt a WHERE a.op_id = o.op_id AND (
        a.status IN ('unclear', 'unconfirmed') OR
        (a.status = 'confirmed' AND a.gone_at IS NULL) OR
        EXISTS (SELECT 1 FROM resource s WHERE s.attempt_id = a.attempt_id) OR
        EXISTS (SELECT 1 FROM pin_write w WHERE w.attempt_id = a.attempt_id) OR
        (a.status = 'released' AND NOT EXISTS (
            SELECT 1 FROM attempt_release l WHERE l.attempt_id = a.attempt_id
            AND l.provider = a.provider AND l.kind = a.kind AND l.label = a.label
        )) OR
        (a.kind = 'instance' AND EXISTS (
            SELECT 1 FROM pin_slot p WHERE p.provider = a.provider
            AND p.instance_id = a.result_id AND p.state = 'removing'
        ))
    )
)
AND NOT EXISTS (
    SELECT 1 FROM deletion d WHERE d.op_id = o.op_id AND (
        d.resolved_at IS NULL OR
        EXISTS (
            SELECT 1 FROM delete_try t WHERE t.delete_id = d.delete_id
            AND (t.outcome = 'in_flight' OR t.effect_resolved_at IS NULL)
        ) OR
        (d.kind = 'instance' AND EXISTS (
            SELECT 1 FROM pin_slot p WHERE p.provider = d.provider
            AND p.instance_id = d.native_id AND p.state = 'removing'
        ))
    )
)"""


def candidates(db: sqlite3.Connection) -> tuple[str, ...]:
    """Return stable identifiers, not a cursor held across transfer transactions."""
    rows = db.execute("SELECT op_id FROM archive_candidates ORDER BY op_id")
    return tuple(row[0] for row in rows)
