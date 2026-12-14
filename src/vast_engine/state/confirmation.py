#!/usr/bin/env python3
# Confirm paid creates under the current writer and installation guards.
"""Record the resource before confirming its attempt, without inferring readiness."""

import sqlite3
from pathlib import Path

from vast_engine.identity import ResourceKind
from vast_engine.state import resources
from vast_engine.state.attempts import (
    AttemptStatus,
    authorize,
    mark_unclear,
    read_attempt,
)
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.connections import Writer
from vast_engine.state.creation_result import CreationResult, advance_creation
from vast_engine.state.database import change
from vast_engine.state.pin_slots import PinSlotError
from vast_engine.state.recovery import require_normal
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp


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
        return prior
    if attempt.status not in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
        message = "No unresolved creation to confirm"
        raise StateError(message)
    resource = persist_result(db, attempt.attempt_id, observation, result.provenance)
    advance_creation(db, attempt.op_id, result)
    return resource


def persist_result(
    db: sqlite3.Connection,
    attempt_id: str,
    observation: resources.Observation,
    provenance: resources.Provenance,
) -> resources.Resource:
    """Store the validated result without choosing a new lifecycle disposition."""
    resource = resources.insert_resource(db, observation, provenance, attempt_id)
    if observation.target.kind is ResourceKind.INSTANCE:
        db.execute(
            "INSERT INTO readiness (attempt_id) VALUES (?)",
            (attempt_id,),
        )
    db.execute(
        "UPDATE attempt SET status = 'confirmed', result_id = ?, changed_at = ? "
        "WHERE attempt_id = ?",
        (observation.target.identity.native_id, observation.at, attempt_id),
    )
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
    except (PinSlotError, resources.ResourceConflictError):
        with change(path, owner, expected, proof) as db:
            mark_unclear(db, proof, result.attempt_id, result.observation.at)
            db.execute(
                "UPDATE attempt SET candidate_id = ? WHERE attempt_id = ? "
                "AND candidate_id IS NULL",
                (result.observation.target.identity.native_id, result.attempt_id),
            )
        raise
