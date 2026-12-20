#!/usr/bin/env python3
# Route operation writes through normal admission or the recovery audit trail.
"""One stamp and verified account per short transaction; no provider I/O."""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import change
from compute_ops.core.state.installation import Installation, installation
from compute_ops.core.state.operation_ids import RecoveryApproval
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_delete import reauthorize
from compute_ops.core.state.recovery_progress import Action, Resolution, repair

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Decision:
    """Expected local state, verified account and timestamp for one decision."""

    expected: Stamp
    proof: VerifiedAccount
    at: int

    def resolution(
        self,
        db: sqlite3.Connection,
        target: TargetCheck,
        action: Action,
    ) -> Resolution | None:
        """Choose the required audit action from the guarded preflight snapshot."""
        if pending_recovery(db) is None:
            return None
        return Resolution(
            action=action,
            kind=target.kind,
            native_id=target.identity.native_id,
            at=self.at,
        )


@contextmanager
def write(
    tree: Installation,
    decision: Decision,
    resolution: Resolution | None,
) -> Iterator[sqlite3.Connection]:
    """Commit inside the installation guard and close before returning evidence."""
    expected, proof = decision.expected, decision.proof
    if resolution is None:
        with change(tree.path, tree, expected, proof) as db:
            yield db
        return
    with connection(tree.path, tree) as db, repair(db, expected, proof, resolution):
        yield db


def renew_consent(
    owner: WriterLock,
    decision: Decision,
    intent: Deletion,
    check: TargetCheck,
) -> None:
    """Retain fresh interactive consent only after the audited renewal commits."""
    owner.activity.require_current(intent.op_id)
    audit = Resolution(
        action=Action.REAUTHORIZE,
        kind=check.kind,
        native_id=check.identity.native_id,
        op_id=intent.op_id,
        at=decision.at,
    )
    with installation(owner.root, owner) as tree, write(tree, decision, audit) as db:
        reauthorize(db, decision.proof, intent, check, decision.at)
    owner.activity.approval = RecoveryApproval(intent.delete_id, decision.expected)
