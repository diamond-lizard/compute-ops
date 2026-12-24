#!/usr/bin/env python3
# Imported by adoption writes: record the target along the path which was agreed.
"""A manual record, or a retention; both audited in recovery, neither lifting it."""

from typing import TYPE_CHECKING

from compute_ops.core.adoption_clear import audit
from compute_ops.core.state.adoption_lookup import Disposition
from compute_ops.core.state.connections import connection
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import write
from compute_ops.core.state.removal import remove_record
from compute_ops.core.state.retention import Retention, retain
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.core.adoption_state import Local
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.operation_write import Decision
    from compute_ops.core.state.resources import Observation, Resource

_NEW_RECORD = (Disposition.MANUAL, Disposition.RETURNED)


def is_new_record(local: Local) -> bool:
    """Return whether the agreed path writes a manual record."""
    return local.candidate.disposition in _NEW_RECORD


def _manual(
    tree: Installation, decision: Decision, live: Observation, local: Local, prefix: str
) -> Resource:
    """Adopt directly; during recovery the write carries the adoption audit."""
    named = audit(live.target, decision.at) if local.recovery else None
    with write(tree, decision, named) as db:
        # Together with the new record, so their label is never unrecorded.
        for old in local.candidate.replaced:
            ref = ResourceId(decision.proof.provider, old)
            remove_record(db, TargetCheck(ref, live.target.kind, Presence.LIVE))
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


def persist(
    owner: WriterLock,
    decision: Decision,
    live: Observation,
    local: Local,
    prefix: str,
) -> Resource:
    """Write the record on the agreed path in its own installation grant."""
    with installation(owner.root, owner) as tree:
        if is_new_record(local):
            return _manual(tree, decision, live, local, prefix)
        return _retention(tree, decision, live, local)
