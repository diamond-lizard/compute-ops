#!/usr/bin/env python3
# Retain a uniquely matched restored target without reviving the original rental.
"""Preserve prior commercial terms and readiness gaps after explicit retention."""

import sqlite3
from dataclasses import dataclass

from vast_engine.identity import ResourceKind
from vast_engine.state import resources
from vast_engine.state.attempts import Attempt, AttemptStatus, read_attempt
from vast_engine.state.bindings import VerifiedAccount
from vast_engine.state.confirmation import persist_result
from vast_engine.state.readiness import readiness
from vast_engine.state.recovery_progress import Action, Resolution, repair
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp


@dataclass(frozen=True, slots=True)
class Retention:
    """The confirmed selector and complete locked live matches for the exact label."""

    attempt_id: str
    selected: resources.Target
    matches: tuple[resources.Observation, ...]
    confirmed: bool


def _validate(decision: Retention, attempt: Attempt, proof: VerifiedAccount) -> None:
    target = decision.selected
    if (
        decision.confirmed is not True
        or decision.matches[0].target != target
        or proof.provider != attempt.provider
        or target.identity.provider != attempt.provider
        or target.kind != attempt.quote.kind
        or target.label != attempt.label
        or attempt.candidate_id not in (None, target.identity.native_id)
    ):
        message = "Retention requires consent and one exact live match"
        raise StateError(message)


def _retain(
    db: sqlite3.Connection,
    attempt: Attempt,
    live: resources.Observation,
) -> resources.Resource:
    target = live.target
    if attempt.status in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
        source = resources.Provenance.RESTORED
        return persist_result(db, attempt.attempt_id, live, source)
    prior = resources.recorded(db, target.identity, target.kind)
    if (
        attempt.status is not AttemptStatus.CONFIRMED
        or target.kind is not ResourceKind.INSTANCE
        or prior is None
        or prior.target != target
        or prior.attempt_id != attempt.attempt_id
        or readiness(db, attempt.attempt_id).ready
    ):
        message = "Only an incomplete restored instance may be retained again"
        raise StateError(message)
    return prior


def retain(
    db: sqlite3.Connection,
    expected: Stamp,
    proof: VerifiedAccount,
    decision: Retention,
) -> resources.Resource:
    """Resolve only the selected historical attempt, never sibling attempts."""
    if len(decision.matches) != 1:
        message = "Retention requires one exact live match"
        raise StateError(message)
    live = decision.matches[0]
    action = Resolution(
        action=Action.RETAIN,
        kind=decision.selected.kind,
        native_id=decision.selected.identity.native_id,
        attempt_id=decision.attempt_id,
        at=live.at,
    )
    with repair(db, expected, proof, action):
        attempt = read_attempt(db, decision.attempt_id)
        _validate(decision, attempt, proof)
        result = db.execute(
            "UPDATE rental SET retained_at = ? WHERE op_id = ? AND retained_at IS NULL "
            "AND cleanup_policy = 'retired' AND EXISTS (SELECT 1 FROM operation o "
            "WHERE o.op_id = rental.op_id AND o.origin_installation <> ?) "
            "AND EXISTS (SELECT 1 FROM attempt WHERE attempt_id = ? "
            "AND gone_at IS NULL)",
            (live.at, attempt.op_id, expected.installation_id, decision.attempt_id),
        )
        if result.rowcount != 1:
            message = "No eligible historical rental for retention"
            raise StateError(message)
        return _retain(db, attempt, live)
