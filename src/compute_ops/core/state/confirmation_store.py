#!/usr/bin/env python3
# Store a validated creation result without choosing a lifecycle disposition.
"""Insert the resource and mark its attempt confirmed in the caller's transaction."""

from typing import TYPE_CHECKING

from compute_ops.core.state import resources
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.attempts import Attempt


def persist_result(
    db: sqlite3.Connection,
    attempt: Attempt,
    observation: resources.Observation,
    provenance: resources.Provenance,
) -> resources.Resource:
    """Store the validated result without choosing a new lifecycle disposition.

    ``attempt`` must have been read in this transaction. A candidate which
    another attempt is confirmed with gives way to a different result.
    """
    attempt_id, native = attempt.attempt_id, observation.target.identity.native_id
    if attempt.candidate_claimed and attempt.candidate_id != native:
        db.execute(
            "UPDATE attempt SET candidate_id = NULL WHERE attempt_id = ?",
            (attempt_id,),
        )
    resource = resources.insert_resource(db, observation, provenance, attempt_id)
    if observation.target.kind is ResourceKind.INSTANCE:
        db.execute(
            "INSERT INTO readiness (attempt_id) VALUES (?)",
            (attempt_id,),
        )
    db.execute(
        "UPDATE attempt SET status = 'confirmed', result_id = ?, changed_at = ? "
        "WHERE attempt_id = ?",
        (native, observation.at, attempt_id),
    )
    return resource
