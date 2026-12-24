#!/usr/bin/env python3
# Spend the single-use dispatch grant and send exactly once.
"""The grant is revoked in memory before anything leaves, whatever the send does."""

from typing import TYPE_CHECKING

from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery import require_normal
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import CreateSend, Unidentified
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_failures import ProviderFailure

type Sent = ResourceId | Unidentified | ProviderFailure


def stored(run: RentalRun) -> Attempt:
    """Read the current attempt as the state now holds it."""
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        return read_attempt(db, run.attempt.attempt_id)


def _require_unsent(run: RentalRun, attempt: Attempt) -> None:
    """Refuse a stale, settled or foreign attempt, from fresh durable state."""
    with installation(run.owner.root) as tree, snapshot(tree) as db:
        require_normal(db)
        verify_account(db, run.proof)
        current = read_attempt(db, attempt.attempt_id)
        row = db.execute(
            "SELECT stage, disposition, origin_installation FROM operation "
            "WHERE op_id = ?",
            (attempt.op_id,),
        ).fetchone()
        home = stamp(db).installation_id
    expected = (f"{attempt.quote.kind.value}_create", "open", home)
    unsent = current.status is AttemptStatus.UNCONFIRMED and not current.candidate_id
    if not unsent or current != attempt or row is None or tuple(row) != expected:
        message = "Dispatch authority is stale or the attempt is already settled"
        raise StateError(message)


def spend(run: RentalRun) -> Attempt:
    """Revoke the grant first, then check it was held and the state still allows."""
    attempt = run.attempt
    held = run.grant.spend(attempt.attempt_id)
    run.owner.activity.require_current(attempt.op_id)
    run.owner.require_root(run.owner.root)
    if not held:
        message = "No unspent dispatch authority for this attempt"
        raise StateError(message)
    _require_unsent(run, attempt)
    return attempt


def send_once(run: RentalRun, send: CreateSend) -> Sent:
    """Send the current attempt once; keep it unclear if the call raised anything."""
    attempt = spend(run)
    try:
        return send(attempt)
    except ProviderCallError as error:
        return error.failure
    except BaseException:
        run.unclear()
        raise
