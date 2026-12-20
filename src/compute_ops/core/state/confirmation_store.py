#!/usr/bin/env python3
# Store a validated creation result without choosing a lifecycle disposition.
"""Insert the resource and mark its attempt confirmed in the caller's transaction."""

from typing import TYPE_CHECKING

from compute_ops.core.state import resources
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3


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
