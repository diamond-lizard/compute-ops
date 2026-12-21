#!/usr/bin/env python3
# Read and write the local side of a manual attempt settlement.
"""Short local units only; provider reads and the prompt happen between them."""

from typing import TYPE_CHECKING, NamedTuple

from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_probe import Liveness, probe
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_progress import Action, Resolution
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.providers.base.verified_account import VerifiedAccount

_OPERATION = "SELECT origin_installation, ended_at FROM operation WHERE op_id = ?"


class Seen(NamedTuple):
    """The durable facts an operator's answer depends on, apart from revision."""

    installation_id: str
    attempt: Attempt


def stored_provider(root: Path, attempt_id: str) -> str:
    """Name the provider of a stored attempt with no account check or effect."""
    with installation(root) as tree, snapshot(tree) as db:
        return read_attempt(db, attempt_id).provider


def view(root: Path, proof: VerifiedAccount, attempt_id: str) -> Seen:
    """Read the attempt; its own unfinished operation must be idle; no writer."""
    with installation(root) as tree:
        with snapshot(tree) as db:
            verify_account(db, proof)
            attempt, first = read_attempt(db, attempt_id), stamp(db)
            origin, ended = db.execute(_OPERATION, (attempt.op_id,)).fetchone()
        if attempt.provider != proof.provider:
            message = "The verified account belongs to another provider"
            raise StateError(message)
        if attempt.status not in (AttemptStatus.UNCONFIRMED, AttemptStatus.UNCLEAR):
            message = f"Attempt is {attempt.status.value}; nothing awaits settlement"
            raise StateError(message)
        own = origin == first.installation_id and ended is None
        if own and probe(tree, attempt.op_id) is not Liveness.INACTIVE:
            message = "The attempt's operation may still be running; inspect it first"
            raise StateError(message)
        with snapshot(tree) as db:
            latest = stamp(db)
    if latest != first:
        message = "Local state changed while it was read; run it again"
        raise StateError(message)
    return Seen(first.installation_id, attempt)


def release_as(
    owner: WriterLock, decision: Decision, attempt: Attempt, reason: ReleaseReason
) -> None:
    """Persist a release in one audited transaction guarded by the decision's stamp."""
    kind, at = attempt.quote.kind, decision.at
    answer = Settlement(
        attempt.attempt_id, kind, attempt.label, negative=True, decision=reason
    )
    with installation(owner.root, owner) as tree:
        with snapshot(tree) as db:
            recovering = pending_recovery(db) is not None
        audit = Resolution(
            action=Action.RELEASE,
            kind=kind,
            attempt_id=attempt.attempt_id,
            op_id=attempt.op_id,
            at=at,
        )
        with write(tree, decision, audit if recovering else None) as db:
            release_attempt(db, decision.proof, answer, at)


def release(
    owner: WriterLock, proof: VerifiedAccount, attempt: Attempt, at: int
) -> None:
    """Persist a manual settlement guarded by the state as just read."""
    with installation(owner.root) as tree, snapshot(tree) as db:
        current = stamp(db)
    decision = Decision(current, proof, at)
    release_as(owner, decision, attempt, ReleaseReason.SETTLEMENT)
