#!/usr/bin/env python3
# Spend a recorded deletion budget one charged send at a time until it is settled.
"""Stop on a refusal, an acknowledgement, absence, or when no try is left."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import RefusedError
from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_verify import close_vanished, confirm_gone
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.operation_effects import Recheck
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import absence_settles

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Sent
    from compute_ops.core.destroy_tries import Tries
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.core.state.unseen_instances import UnseenInstance


class BudgetSpentError(StateError):
    """Raised when a deletion's recorded budget has no tries left to spend."""


def recheck(tries: Tries, intent: Deletion, check: TargetCheck) -> None:
    """Close an interrupted try, or a vanished target, against a fresh look."""
    settle(tries.owner, tries.decision(), Recheck(intent.delete_id, check))


def unsettled(tries: Tries, sent: Sent) -> Exception | None:
    """Stop on a refusal, with or without a reason; else return what is left."""
    if sent.reply is Reply.REFUSED:
        raise sent.error or RefusedError(tries.target)
    return sent.error


def _ended(hidden: UnseenInstance | None, otherwise: Exception) -> Exception:
    """Keep an unseen instance pending however its budget ended."""
    if hidden is None:
        return otherwise
    return UnseenPendingError(hidden, acknowledged=False)


def spend(tries: Tries, intent: Deletion, check: TargetCheck) -> bool:
    """Spend tries until the target is settled, refused or the budget is gone.

    After any dispatch that did not settle the target, every further try waits
    and looks again first, whether or not the provider gave a reason. An
    acknowledged instance delete ends the sends: only a later listing without
    the instance settles it, else ``AcknowledgedError``. An unseen instance is
    sent to although unlisted. Acknowledged, such a listing settles it too where
    the key sees every instance and its record fits; else, and when its tries
    are spent, ``UnseenPendingError``. A failed rental's instance whose delete
    was never answered is also sent to before its absence may close the
    deletion. Return True where nothing was sent and the absence made it deleted.
    """
    root, target = tries.owner.root, tries.target
    failure: Exception | None = None
    retrying, unsent = False, True
    while True:
        intent = tries.fresh(intent.delete_id)
        if intent.outcome is not DeleteOutcome.PENDING:
            spent = BudgetSpentError("The recorded deletion budget is spent")
            raise _ended(tries.unseen(), failure or spent)
        if retrying:
            tries.sleep(intent.budget.wait_s)
            check = tries.refreshed(check)
        sighted = tries.proof.sees_every_instance
        if check.presence is Presence.ABSENT and absence_settles(
            root, target.identity, target.kind, sighted=sighted
        ):
            return close_vanished(tries, intent, check) and unsent
        if intent.in_flight:
            recheck(tries, intent, check)
            continue
        sent, unsent = tries.attempt(intent, check), False
        hidden = tries.unseen()
        acked = sent.reply is Reply.DELETED
        if hidden and acked and (hidden.misfit or not sighted):
            raise UnseenPendingError(hidden, acknowledged=True)
        after = tries.fresh(intent.delete_id)
        if after.outcome is DeleteOutcome.DELETED:
            return False
        if acked:
            confirm_gone(tries, after)
            return False
        failure = unsettled(tries, sent)
        retrying = True
