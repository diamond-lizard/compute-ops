#!/usr/bin/env python3
# Retain a uniquely matched restored target without reviving the original rental.
"""Preserve prior commercial terms and readiness gaps after explicit retention."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.recovery_progress import Action, Resolution, repair
from compute_ops.core.state.retention_match import retain_match
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sightings import record_sighting
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state import resources
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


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
        or (
            attempt.candidate_id not in (None, target.identity.native_id)
            and not attempt.candidate_claimed
        )
    ):
        message = "Retention requires consent and one exact live match"
        raise StateError(message)


def retain(
    db: sqlite3.Connection,
    expected: Stamp,
    proof: VerifiedAccount,
    decision: Retention,
) -> resources.Resource:
    """Resolve only the selected historical attempt, never sibling attempts.

    ``retained_at`` waives an instance's incomplete readiness, so only an instance
    sets it, once. A volume needs the same eligible historical rental but leaves
    the rental's marker alone, so it neither waives nor precludes anything else.
    """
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
        instance = attempt.quote.kind is ResourceKind.INSTANCE
        result = db.execute(
            "UPDATE rental SET retained_at = CASE WHEN ?1 THEN ?2 "
            "ELSE retained_at END WHERE op_id = ?3 AND cleanup_policy = 'retired' "
            "AND (retained_at IS NULL OR NOT ?1) AND EXISTS (SELECT 1 FROM "
            "operation o WHERE o.op_id = rental.op_id AND o.origin_installation "
            "<> ?4) AND EXISTS (SELECT 1 FROM attempt WHERE attempt_id = ?5 "
            "AND gone_at IS NULL)",
            (
                instance,
                live.at,
                attempt.op_id,
                expected.installation_id,
                attempt.attempt_id,
            ),
        )
        if result.rowcount != 1:
            message = "No eligible historical rental for retention"
            raise StateError(message)
        kept = retain_match(db, attempt, live)
        record_sighting(db, live.target.identity, live.target.kind, live.at)
        return kept
