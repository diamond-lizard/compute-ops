#!/usr/bin/env python3
# Hold the writer, the target and the one charged send of a recorded deletion.
"""Every send is charged first and settled after; the writer is held throughout."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from vast_engine.destroy_send import Sent, Subject, observed, send
from vast_engine.state.database import snapshot
from vast_engine.state.delete_evidence import DeleteReport, Reply
from vast_engine.state.deletions import Deletion, deletion
from vast_engine.state.installation import installation
from vast_engine.state.operation_effects import Receipt
from vast_engine.state.operation_handoff import debit, settle
from vast_engine.state.operation_steps import finish
from vast_engine.state.operation_write import Decision
from vast_engine.state.snapshots import local_evidence
from vast_engine.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable

    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.deletion_types import DeleteBudget, TargetCheck
    from vast_engine.state.locks import WriterLock
    from vast_engine.state_access import StateAccess
    from vast_engine.vast_client import VastClient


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
