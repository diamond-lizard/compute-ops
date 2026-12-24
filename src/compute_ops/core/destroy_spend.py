#!/usr/bin/env python3
# Spend a recorded deletion budget one charged send at a time until it is settled.
"""Stop on a refusal, an acknowledgement, absence, or when no try is left."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import RefusedError
from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_verify import confirm_gone
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.operation_effects import Absence, Recheck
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


def _closed(tries: Tries, intent: Deletion, check: TargetCheck) -> None:
    """Close a vanished target without a send."""
    recheck(tries, intent, check)
    if tries.fresh(intent.delete_id).outcome is DeleteOutcome.PENDING:
        # Held back for a send, but the operator was shown a close without one.
        settle(tries.owner, tries.decision(), Absence(check))


def spend(tries: Tries, intent: Deletion, check: TargetCheck, *, closing: bool) -> None:
    """Spend tries until the target is settled, refused or the budget is gone.

    After any dispatch that did not settle the target, every further try waits
    and looks again first, whether or not the provider gave a reason. An
    acknowledged instance delete ends the sends: only a later listing without
    the instance settles it, else ``AcknowledgedError``. An unseen instance is
    sent to although unlisted, and ends in ``UnseenPendingError``:
    at once on an acknowledgement, else when its tries are spent. So is a failed
    rental's instance whose delete was never answered, unless ``closing``: the
    operator was shown that its pending deletion closes without a send.
    """
    root, target = tries.owner.root, tries.target
    failure: Exception | None = None
    retrying = False
    while True:
        intent = tries.fresh(intent.delete_id)
        if intent.outcome is not DeleteOutcome.PENDING:
            spent = BudgetSpentError("The recorded deletion budget is spent")
            raise _ended(tries.unseen(), failure or spent)
        if retrying:
            tries.sleep(intent.budget.wait_s)
            check = tries.refreshed(check)
        absent = check.presence is Presence.ABSENT and tries.unseen() is None
        if absent and (closing or absence_settles(root, target.identity, target.kind)):
            _closed(tries, intent, check)
            return
        if intent.in_flight:
            recheck(tries, intent, check)
            continue
        sent = tries.attempt(intent, check)
        hidden = tries.unseen()
        if hidden and sent.reply is Reply.DELETED:
            raise UnseenPendingError(hidden, acknowledged=True)
        after = tries.fresh(intent.delete_id)
        if after.outcome is DeleteOutcome.DELETED:
            return
        if sent.reply is Reply.DELETED:
            confirm_gone(tries, after)
            return
        failure = unsettled(tries, sent)
        retrying = True
