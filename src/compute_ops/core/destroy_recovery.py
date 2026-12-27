#!/usr/bin/env python3
# Open a destruction's deletion, honouring a pending restoration recovery.
"""Recovery needs a fresh interactive answer, bound to what the operator was shown."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import CHANGED, ChangedAnswerError
from compute_ops.core.destroy_spend import recheck
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.deletions import Deletion, pending_for
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_write import renew_consent
from compute_ops.core.state.operations import begin, resume
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.recovery_delete import require_interactive
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import absence_settles

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.destroy_tries import Tries
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.transactions import Stamp


def renewed(
    tries: Tries, pending: Deletion, check: TargetCheck
) -> tuple[Deletion, TargetCheck]:
    """Renew consent for the original remaining budget of an interrupted deletion.

    A try still in flight is first closed as uncertain against the live look,
    which spends nothing and never refunds it; if that was the last try the
    deletion is then exhausted and nothing may be renewed or sent. The renewal
    binds to the state just reached, which only this writer has moved since the
    answer was checked against the preview.
    """
    if pending.in_flight:
        recheck(tries, pending, check)
        pending = tries.fresh(pending.delete_id)
        if pending.outcome is not DeleteOutcome.PENDING:
            return pending, check
    choice = tries.decision()
    check = replace(check, interactive_at=choice.expected)
    renew_consent(tries.owner, choice, pending, check)
    return pending, check


def start(
    tries: Tries,
    check: TargetCheck,
    seen: Stamp | None,
    confirmation: Confirmation,
) -> tuple[Deletion, TargetCheck]:
    """Open the deletion, or continue the pending one with its own budget.

    While a restoration recovery is pending the answer must have been
    interactive and given against the recovery the preview showed: advance
    consent, or a stamp that differs from the previewed one (a restore that
    landed while the operator was asked, or a pending disposal finished
    earlier in the same run) is refused, before anything is recorded or sent;
    run the command again. The check carries the stamp the answer was bound
    to and is returned for every later charge. A pending deletion is resumed
    and, while a delete may still go out, its consent renewed for what remains
    of its original budget, after any try left in flight has been reconciled.
    """
    owner = tries.owner
    with installation(owner.root) as tree, snapshot(tree) as db:
        pending = pending_for(db, check)
        recovering = pending_recovery(db) is not None
        if recovering and confirmation.given_in_advance:
            require_interactive(db, check)
    choice = tries.decision()
    if recovering:
        if seen != choice.expected:
            raise ChangedAnswerError(CHANGED)
        check = replace(check, interactive_at=seen)
    if pending is not None:
        resume(owner, choice, pending.op_id)
        target = tries.target
        sighted = tries.proof.sees_every_instance
        sends = check.presence is Presence.LIVE or not absence_settles(
            owner.root, target.identity, target.kind, sighted=sighted
        )
        if recovering and sends:
            return renewed(tries, pending, check)
        return pending, check
    if tries.budget is None:
        raise ChangedAnswerError(CHANGED)
    started = begin(owner, choice, Consent(check, tries.budget, confirmed=True))
    if not isinstance(started, Deletion):
        message = "Expected a deletion"
        raise StateError(message)
    return started, check
