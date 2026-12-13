#!/usr/bin/env python3
# Supply verified positive identification or explicitly confirmed manual adoption.
"""Bind a unique target to a dispatch without inferring payment or trust."""

import re
import sqlite3
from dataclasses import dataclass

from vast_engine.identity import ResourceKind
from vast_engine.state.attempts import Attempt, authorize
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.resources import (
    Observation,
    Provenance,
    Resource,
    insert_resource,
)
from vast_engine.state.schema import StateError
from vast_engine.state.values import require_enum


@dataclass(frozen=True, slots=True)
class CreationResult:
    """An accepted create reply or a verified unique match for an original attempt."""

    attempt_id: str
    observation: Observation
    provenance: Provenance

    def check(self, attempt: Attempt) -> None:
        """Reject mismatched identity, kind, label or earlier candidate evidence."""
        require_enum(self.provenance, Provenance)
        target = self.observation.target
        key = target.identity
        if (
            attempt.provider != key.provider
            or attempt.quote.kind is not target.kind
            or target.label != attempt.label
            or attempt.candidate_id not in (None, key.native_id)
            or self.provenance not in (Provenance.RENTAL, Provenance.RECOVERED)
        ):
            message = "Creation evidence conflicts with the original attempt"
            raise StateError(message)


def adopt_manual(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    observation: Observation,
    prefix: str,
) -> Resource:
    """Persist an explicitly approved, rechecked live target without rental rights."""
    target = observation.target
    authorize(db, proof, target.identity.provider)
    head, _, suffix = target.label.rpartition("_")
    if (
        head != prefix
        or not re.fullmatch(r"[A-Za-z0-9_]{1,31}", head)
        or not re.fullmatch(r"[0-9a-fA-F]{32}", suffix)
    ):
        message = "Manual adoption requires a complete tool label"
        raise StateError(message)
    conflict = db.execute(
        "SELECT 1 FROM attempt WHERE provider = ? AND kind = ? "
        "AND status IN ('unconfirmed', 'unclear') AND (label = ? OR candidate_id = ?)",
        (proof.provider, target.kind.value, target.label, target.identity.native_id),
    ).fetchone()
    if conflict:
        message = "Resolve the linked attempt before manual adoption"
        raise StateError(message)
    return insert_resource(db, observation, Provenance.MANUAL, None)


def advance_creation(
    db: sqlite3.Connection,
    op_id: str,
    result: CreationResult,
) -> None:
    """Advance the original rental or preserve cleanup for later identification."""
    instance = result.observation.target.kind is ResourceKind.INSTANCE
    stage = "ssh" if instance else "instance_create"
    disposition = "open"
    if result.provenance is Provenance.RECOVERED:
        stage = "cleanup_instance" if instance else "cleanup_volume"
        disposition = "unresolved"
        db.execute(
            "UPDATE rental SET cleanup_policy = 'required', "
            "volume_cleanup = CASE WHEN volume_cleanup = 'conditional' "
            "THEN 'required' ELSE volume_cleanup END WHERE op_id = ?",
            (op_id,),
        )
    db.execute(
        "UPDATE operation SET stage = ?, disposition = ?, changed_at = ? "
        "WHERE op_id = ?",
        (stage, disposition, result.observation.at, op_id),
    )
