#!/usr/bin/env python3
# Revalidate rental-specific authority on every cleanup debit.
"""A linked volume never grants authority over its current occupant."""

from typing import TYPE_CHECKING

from compute_ops.core.state.cleanup_state import Cleanup, cleanup_state
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.unlisted_sends import VolumeHeldError, require_unclaimed
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletions import Deletion


def _check_lookup(db: sqlite3.Connection, work: Cleanup, check: TargetCheck) -> None:
    """Demand a new complete negative observation before each speculative cleanup."""
    instance = work.instance
    if not instance or instance.identity is not None:
        return
    evidence = check.negative
    if (
        evidence is None
        or evidence.attempt_id != instance.attempt_id
        or evidence.label != instance.label
        or evidence.observed != stamp(db)
    ):
        message = "Recheck the unresolved instance label before volume cleanup"
        raise StateError(message)


def require_target(db: sqlite3.Connection, work: Cleanup, check: TargetCheck) -> None:
    """Require the exact confirmed target, still owned and eligible for cleanup."""
    kind = work.first
    origin = work.instance if kind is ResourceKind.INSTANCE else work.volume
    if (
        work.policy != "required"
        or kind is not check.kind
        or origin is None
        or origin.identity != check.identity
        or origin.exhausted
        or check.presence is Presence.UNKNOWN
        or (check.presence is Presence.ABSENT and kind is ResourceKind.VOLUME)
    ):
        message = "Not an eligible live cleanup target in the required order"
        raise StateError(message)
    owned = db.execute(
        "SELECT 1 FROM resource WHERE attempt_id = ? AND provider = ? AND kind = ? "
        "AND native_id = ? AND provenance IN ('rental', 'recovered')",
        (origin.attempt_id, *check.key),
    ).fetchone()
    if not owned:
        message = "Cannot establish ownership of this rental target"
        raise StateError(message)
    if kind is ResourceKind.VOLUME:
        if work.volume_policy != "required":
            message = "No fresh volume cleanup remains authorized"
            raise StateError(message)
        _check_lookup(db, work, check)


def require_order(db: sqlite3.Connection, intent: Deletion, check: TargetCheck) -> None:
    """Never let an old volume instruction skip a newly identified instance."""
    rental = db.execute(
        "SELECT 1 FROM rental WHERE op_id = ?",
        (intent.op_id,),
    ).fetchone()
    if rental:
        work = cleanup_state(db, intent.op_id)
        if intent.budget != work.budget:
            message = "Cleanup budget does not match the rental"
            raise StateError(message)
        require_target(db, work, check)
    elif check.kind is ResourceKind.VOLUME:
        require_instance_gone(db, check)


def require_instance_gone(db: sqlite3.Connection, check: TargetCheck) -> None:
    """Check the fresh-volume link even after automatic volume tries run out."""
    require_unclaimed(db, check.identity)
    linked = db.execute(
        "SELECT a.op_id FROM resource r JOIN attempt a USING (attempt_id) "
        "JOIN rental t USING (op_id) JOIN operation o USING (op_id) "
        "JOIN installation i ON o.origin_installation = i.installation_id "
        "WHERE r.provider = ? AND r.kind = ? AND r.native_id = ? "
        "AND t.attachment = 'fresh' AND t.retained_at IS NULL "
        "AND o.disposition IN ('open', 'unresolved', 'failed')",
        check.key,
    ).fetchone()
    if linked:
        work = cleanup_state(db, linked[0])
        if work.first is ResourceKind.INSTANCE:
            message = "Confirm removal of the rental instance before its volume"
            raise VolumeHeldError(message)
        _check_lookup(db, work, check)
