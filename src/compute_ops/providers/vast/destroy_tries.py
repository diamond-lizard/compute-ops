#!/usr/bin/env python3
# Hold the writer, the target and the one charged send of a recorded deletion.
"""Every send is charged first and settled after; the writer is held throughout."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.deletions import Deletion, deletion
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operation_steps import finish
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.vast.destroy_send import Sent, Subject, observed, send
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.deletion_types import DeleteBudget, TargetCheck
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class Tries:
    """The writer, the proven account and the one target being destroyed."""

    client: VastClient
    access: StateAccess
    owner: WriterLock
    proof: VerifiedAccount
    subject: Subject
    budget: DeleteBudget
    sleep: Callable[[float], None]

    def decision(self) -> Decision:
        """Take the latest stamp, since every earlier step moved it."""
        stamp = local_evidence(self.owner.root).observed
        return Decision(stamp, self.proof, self.access.clock())

    def fresh(self, delete_id: str) -> Deletion:
        """Read the deletion's current budget and outcome."""
        with installation(self.owner.root) as tree, snapshot(tree) as db:
            return deletion(db, delete_id)

    def release(self, op_id: str) -> None:
        """Release the execution lock if settlement did not already."""
        if self.owner.activity.current == op_id:
            finish(self.owner, op_id)

    def attempt(self, intent: Deletion, check: TargetCheck) -> Sent:
        """Charge one try, send once, then settle exactly what came back."""
        spent = debit(self.owner, self.decision(), intent, check)
        sent = send(self.client, self.subject)
        if sent.reply is Reply.NOT_FOUND:
            sent = replace(sent, listing=self.listing())
        report = DeleteReport(sent.reply, sent.listing)
        settle(self.owner, self.decision(), Receipt(spent, report))
        return sent

    def listing(self) -> TargetCheck | None:
        """Look the target up after a not-found reply; a failure proves nothing."""
        try:
            return observed(self.client, self.subject)
        except VastApiError:
            return None
