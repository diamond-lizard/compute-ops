#!/usr/bin/env python3
# Record one agreed target in a single guarded transaction, under the writer.
"""A manual record, or a retention; both audited in recovery, neither lifting it."""

from typing import TYPE_CHECKING

from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.connections import connection
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import Decision, write
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.recovery_progress import Action, Resolution
from compute_ops.core.state.resources import Observation
from compute_ops.core.state.retention import Retention, retain
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.adoption_state import Local
    from compute_ops.core.adoption_types import Evidence
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.verified_account import VerifiedAccount


def _manual(
    tree: Installation, decision: Decision, live: Observation, local: Local, prefix: str
) -> Resource:
    """Adopt directly; during recovery the write carries the adoption audit."""
    target = live.target
    audit = Resolution(
        action=Action.ADOPT,
        kind=target.kind,
        native_id=target.identity.native_id,
        at=decision.at,
    )
    with write(tree, decision, audit if local.recovery else None) as db:
        return adopt_manual(db, decision.proof, live, prefix)


def _retention(
    tree: Installation, decision: Decision, live: Observation, local: Local
) -> Resource:
    """Settle only the one historical attempt the operator was shown."""
    attempt_id = local.candidate.attempt_id
    if attempt_id is None:
        message = "A retention names the historical attempt it settles"
        raise StateError(message)
    chosen = Retention(attempt_id, live.target, (live,), confirmed=True)
    with connection(tree.path, tree) as db:
        return retain(db, decision.expected, decision.proof, chosen)


def record(
    owner: WriterLock,
    proof: VerifiedAccount,
    agreed: tuple[Evidence, Local],
    prefix: str,
    at: int,
) -> Resource:
    """Persist the path the operator agreed to, from freshly inspected pins."""
    evidence, local = agreed
    target = evidence.target
    pins = None
    if target.kind is ResourceKind.INSTANCE:
        pins = inspect_pins(owner.root / "active")
    live = Observation(target, at, pins)
    decision = Decision(local.stamp, proof, at)
    with installation(owner.root, owner) as tree:
        if local.candidate.disposition is Disposition.MANUAL:
            return _manual(tree, decision, live, local, prefix)
        return _retention(tree, decision, live, local)
