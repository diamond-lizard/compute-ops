#!/usr/bin/env python3
# Record independent SSH and initial pin facts for an active rental only.
"""A bootstrap file can repair pin bookkeeping, never an absent SSH result."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.pin_instances import require_instance
from compute_ops.core.state.pins import still_pending
from compute_ops.core.state.readiness import Readiness, readiness, require_stage
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PendingPin, PinTarget
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _startup(db: sqlite3.Connection, attempt_id: str, target: PinTarget) -> Readiness:
    """Require the same active rental, instance and recorded endpoint."""
    facts = readiness(db, attempt_id)
    require_stage(db, facts, "ssh")
    if facts.instance != target.instance or facts.endpoint != target.endpoint:
        message = "Bootstrap target differs from recorded startup evidence"
        raise StateError(message)
    return facts


def reserve_bootstrap(
    db: sqlite3.Connection,
    attempt_id: str,
    target: PinTarget,
    at: int,
) -> None:
    """Consume the one first-use opportunity even if the file never appears."""
    facts = readiness(db, attempt_id)
    require_stage(db, facts, "ssh")
    if facts.instance != target.instance or facts.endpoint is not None:
        message = "Bootstrap already started or instance identity changed"
        raise StateError(message)
    db.execute(
        "UPDATE readiness SET bootstrap_started_at = ?, bootstrap_endpoint = ? "
        "WHERE attempt_id = ?",
        (at, target.endpoint, attempt_id),
    )


def record_ssh(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    pending: PendingPin,
    at: int,
) -> None:
    """Save successful SSH separately from the subsequently verified pin file."""
    target = pending.request.target
    authorize(db, proof, target.instance.provider)
    if not still_pending(db, pending):
        message = "Cannot record SSH for a stale pin write"
        raise StateError(message)
    instance = require_instance(db, target)
    attempt_id = pending.request.attempt_id
    if attempt_id is None or instance.attempt_id != attempt_id:
        message = "Independent pinning cannot establish startup SSH"
        raise StateError(message)
    facts = _startup(db, attempt_id, target)
    if facts.ssh_at is None:
        db.execute(
            "UPDATE readiness SET ssh_at = ? WHERE attempt_id = ?",
            (checked_integer(at), attempt_id),
        )


def record_bootstrap_pin(
    db: sqlite3.Connection,
    attempt_id: str,
    target: PinTarget,
    fingerprint: str,
    at: int,
) -> None:
    """Persist the original fingerprint, advancing only with recorded SSH success."""
    facts = _startup(db, attempt_id, target)
    db.execute(
        "UPDATE readiness SET bootstrap_fingerprint = ?, pin_confirmed_at = ?, "
        "evidence_revision = ? WHERE attempt_id = ?",
        (fingerprint, at, stamp(db).revision, attempt_id),
    )
    if facts.ssh_at is not None:
        stage = "mount" if facts.volume is not None else "completion"
        db.execute(
            "UPDATE operation SET stage = ?, changed_at = ? WHERE op_id = ?",
            (stage, at, facts.op_id),
        )
