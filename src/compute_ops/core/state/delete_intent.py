#!/usr/bin/env python3
# Persist a confirmed deletion decision before any try can be charged.
"""Keep the provider, account, kind and native identifier fixed for the operation."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.cleanup_gate import require_instance_gone
from compute_ops.core.state.deletion_types import DeleteBudget, Presence, TargetCheck
from compute_ops.core.state.deletions import Deletion, deletion, pending_for
from compute_ops.core.state.recovery_delete import require_interactive
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state.operation_ids import OperationIds
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Consent:
    """Explicit decision after preview and revalidation of this target."""

    target: TargetCheck
    budget: DeleteBudget
    confirmed: bool


def authorize_delete(
    slot: OperationIds,
    proof: VerifiedAccount,
    consent: Consent,
    at: int,
) -> Deletion:
    """Open an explicit operation, including when no resource row exists."""
    db = slot.db
    target = consent.target
    authorize(db, proof, target.identity.provider)
    checked_integer(at)
    require_interactive(db, target)
    if consent.confirmed is not True or target.presence is not Presence.LIVE:
        message = "Explicit confirmation and a verified live target are required"
        raise StateError(message)
    if pending_for(db, target) is not None:
        message = "Continue the pending deletion with its original budget"
        raise StateError(message)
    if target.kind is ResourceKind.VOLUME:
        require_instance_gone(db, target)
    op_id = slot.unused()
    db.execute(
        "INSERT INTO operation (op_id, provider, origin_installation, purpose, "
        "stage, disposition, started_at, changed_at) "
        "VALUES (?, ?, ?, 'destruction', 'deletion', 'open', ?, ?)",
        (op_id, proof.provider, stamp(db).installation_id, at, at),
    )
    return insert_intent(slot, target, consent.budget, at)


def insert_intent(
    slot: OperationIds,
    target: TargetCheck,
    budget: DeleteBudget,
    at: int,
) -> Deletion:
    """Copy authority from the originating operation in the current installation."""
    db, op_id = slot.db, slot.op_id
    delete_id = slot.next_id()
    current = stamp(db)
    inserted = db.execute(
        "INSERT INTO deletion (delete_id, op_id, provider, kind, native_id, "
        "authority, authorized_at, authorization_installation, authorized_revision, "
        "max_tries, wait_s, outcome, changed_at) "
        "SELECT ?, op_id, provider, ?, ?, CASE purpose WHEN 'destruction' "
        "THEN 'explicit' ELSE 'failed_rental' END, ?, origin_installation, "
        "?, ?, ?, 'pending', ? FROM operation WHERE op_id = ? AND provider = ? "
        "AND origin_installation = ? AND ended_at IS NULL "
        "AND (purpose = 'destruction' OR stage = 'cleanup_' || ?)",
        (
            delete_id,
            target.kind.value,
            target.identity.native_id,
            at,
            current.revision,
            budget.max_tries,
            budget.wait_s,
            at,
            op_id,
            target.identity.provider,
            current.installation_id,
            target.kind.value,
        ),
    )
    if inserted.rowcount != 1:
        message = "No matching operation for this deletion"
        raise StateError(message)
    return deletion(db, delete_id)
