#!/usr/bin/env python3
# Guard explicit recovery deletes with revalidated, interactive authority.
"""Normal consent never substitutes for an interactive recovery decision."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import authorize
from compute_ops.core.state.deletions import Deletion, pending_for
from compute_ops.core.state.recovery import pending_recovery, require_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unlisted_sends import may_send
from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.operation_ids import Coverage
    from compute_ops.providers.base.verified_account import VerifiedAccount

ADVANCE_REFUSED = """Restoration recovery is active, so advance consent (--yes) is \
not accepted; omit advance consent and run the command again to answer interactively"""


def require_interactive(db: sqlite3.Connection, check: TargetCheck) -> None:
    """Only a freshly revalidated interactive answer may open a recovery session."""
    recovery = pending_recovery(db)
    if recovery and check.interactive_at != recovery.current:
        raise StateError(ADVANCE_REFUSED)


def reauthorize(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    previous: Deletion,
    check: TargetCheck,
    at: int,
) -> None:
    """Log fresh consent in a reauthorization repair, preserving the original budget."""
    authorize(db, proof, previous.identity.provider)
    previous.check_target(check)
    current = require_recovery(db).current
    if (
        check.interactive_at != current
        or previous.issued.installation_id != current.installation_id
        or not may_send(db, check)
        or previous != pending_for(db, check)
        or previous.in_flight
        or not previous.remaining
    ):
        message = "Reconcile the delete and obtain fresh interactive consent"
        raise StateError(message)
    db.execute(
        "UPDATE operation SET changed_at = ? WHERE op_id = ?",
        (checked_integer(at), previous.op_id),
    )


def require_session(
    scope: Coverage,
    intent: Deletion,
    check: TargetCheck,
) -> None:
    """Require the live loop's decision and reject it after interruption or renewal."""
    db = scope.db
    current = pending_recovery(db)
    if current is None:
        return
    approved = check.interactive_at
    if approved is None or approved.installation_id != current.current.installation_id:
        message = "Pending recovery deletion needs interactive consent"
        raise StateError(message)
    approval = scope.approval
    if (
        approval is None
        or approval.delete_id != intent.delete_id
        or approval.observed != approved
    ):
        message = "Resume requires fresh interactive consent for the remaining budget"
        raise StateError(message)
    latest = db.execute(
        "SELECT max(revision) FROM restoration_action WHERE installation_id = ? "
        "AND provider = ? AND kind = ? AND native_id = ? "
        "AND action IN ('authorize', 'reauthorize')",
        (approved.installation_id, *check.key),
    ).fetchone()[0]
    interrupted = db.execute(
        "SELECT 1 FROM delete_try WHERE delete_id = ? AND reason_code = 'interrupted' "
        "AND charged_revision >= ? LIMIT 1",
        (intent.delete_id, approved.revision),
    ).fetchone()
    if (
        latest != approved.revision + 1
        or approved.revision < intent.issued.revision
        or interrupted
    ):
        message = "Stale recovery decision; confirm the remaining budget interactively"
        raise StateError(message)
