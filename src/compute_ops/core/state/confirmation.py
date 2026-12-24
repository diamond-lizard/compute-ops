#!/usr/bin/env python3
# Confirm paid creates under the current writer and installation guards.
"""Record the resource before confirming its attempt, without inferring readiness."""

from typing import TYPE_CHECKING

from compute_ops.core.state import resources
from compute_ops.core.state.attempts import (
    AttemptStatus,
    authorize,
    mark_unclear,
    read_attempt,
)
from compute_ops.core.state.confirmation_store import persist_result
from compute_ops.core.state.creation_result import CreationResult, advance_creation
from compute_ops.core.state.database import change
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sightings import record_sighting

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.connections import Writer
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _sight(db: sqlite3.Connection, result: CreationResult) -> None:
    """Record a sighting for a lookup match only; a create reply is none."""
    if result.looked_up or result.provenance is resources.Provenance.RECOVERED:
        target, at = result.observation.target, result.observation.at
        record_sighting(db, target.identity, target.kind, at)


def confirm(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    result: CreationResult,
) -> resources.Resource:
    """Confirm a dispatch in one write, allowing only an identical replay."""
    require_normal(db)
    attempt = read_attempt(db, result.attempt_id)
    authorize(db, proof, attempt.provider)
    result.check(attempt)
    observation = result.observation
    target = observation.target
    if attempt.status is AttemptStatus.CONFIRMED:
        prior = resources.recorded(db, target.identity, target.kind)
        if (
            prior is None
            or prior.target != target
            or prior.attempt_id != attempt.attempt_id
            or prior.provenance != result.provenance
        ):
            message = "Confirmed attempt has a different or removed resource"
            raise StateError(message)
        _sight(db, result)
        return prior
    if attempt.status not in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
        message = "No unresolved creation to confirm"
        raise StateError(message)
    resource = persist_result(db, attempt.attempt_id, observation, result.provenance)
    advance_creation(db, attempt.op_id, result)
    _sight(db, result)
    return resource


def record_result(
    path: Path,
    owner: Writer,
    expected: Stamp,
    proof: VerifiedAccount,
    result: CreationResult,
) -> resources.Resource:
    """Preserve a validated candidate if the resource or slot cannot be claimed."""
    try:
        with change(path, owner, expected, proof) as db:
            return confirm(db, proof, result)
    except PinSlotError, ResourceConflictError:
        with change(path, owner, expected, proof) as db:
            seen = result.observation
            native = seen.target.identity.native_id
            mark_unclear(db, proof, result.attempt_id, seen.at, native)
        raise
