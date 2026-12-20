#!/usr/bin/env python3
# Spend a recorded deletion budget one charged send at a time until it is settled.
"""Stop on a refusal, on the target's absence, or when no try is left."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import DeleteOutcome, Presence
from compute_ops.core.state.operation_effects import Recheck
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.destroy_send import Sent, observed

if TYPE_CHECKING:
    from compute_ops.core.state.deletion_types import TargetCheck
    from compute_ops.core.state.deletions import Deletion
    from compute_ops.providers.vast.destroy_tries import Tries
    from compute_ops.providers.vast.vast_errors import VastApiError


def recheck(tries: Tries, intent: Deletion, check: TargetCheck) -> None:
    """Close an interrupted try, or a vanished target, against a fresh look."""
    settle(tries.owner, tries.decision(), Recheck(intent.delete_id, check))


def unsettled(sent: Sent) -> VastApiError | None:
    """Stop on a refusal; otherwise return what left the outcome unsettled."""
    if sent.reply is Reply.REFUSED and sent.error is not None:
        raise sent.error
    return sent.error


def spend(tries: Tries, intent: Deletion, check: TargetCheck) -> None:
    """Spend tries until the target is settled, refused or the budget is gone."""
    failure: VastApiError | None = None
    while True:
        intent = tries.fresh(intent.delete_id)
        if intent.outcome is not DeleteOutcome.PENDING:
            spent = StateError("The recorded deletion budget is spent")
            raise failure or spent
        if failure is not None:
            tries.sleep(intent.budget.wait_s)
            fresh = observed(tries.client, tries.subject)
            check = replace(fresh, interactive_at=check.interactive_at)
        if check.presence is Presence.ABSENT:
            recheck(tries, intent, check)
            return
        if intent.in_flight:
            recheck(tries, intent, check)
            continue
        sent = tries.attempt(intent, check)
        if sent.confirmed:
            return
        failure = unsettled(sent)
