#!/usr/bin/env python3
# Spend a recorded deletion budget one charged send at a time until it is settled.
"""Stop on a refusal, on the target's absence, or when no try is left."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import RefusedError
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.operation_effects import Recheck
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import Sent
    from compute_ops.core.destroy_tries import Tries
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.deletions import Deletion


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


def spend(tries: Tries, intent: Deletion, check: TargetCheck) -> None:
    """Spend tries until the target is settled, refused or the budget is gone.

    After any dispatch that did not settle the target, every further try waits
    and looks again first, whether or not the provider gave a reason.
    """
    failure: Exception | None = None
    retrying = False
    while True:
        intent = tries.fresh(intent.delete_id)
        if intent.outcome is not DeleteOutcome.PENDING:
            spent = BudgetSpentError("The recorded deletion budget is spent")
            raise failure or spent
        if retrying:
            tries.sleep(intent.budget.wait_s)
            check = tries.refreshed(check)
        if check.presence is Presence.ABSENT:
            recheck(tries, intent, check)
            return
        if intent.in_flight:
            recheck(tries, intent, check)
            continue
        sent = tries.attempt(intent, check)
        if sent.confirmed:
            return
        failure = unsettled(tries, sent)
        retrying = True
