#!/usr/bin/env python3
# Hold the writer, the target and the one charged send of a recorded deletion.
"""Every send is charged first and settled after; the writer is held throughout."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.destroy_gone import known
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.deletion_types import Presence, TargetCheck
from compute_ops.core.state.deletions import Deletion, deletion
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operation_steps import finish
from compute_ops.core.state.operation_write import Decision
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.unseen_instances import unseen_instance
from compute_ops.core.volume_instance import require_free

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.deletion_port import DeletionPort, Sent, Target
    from compute_ops.core.progress_preference import ProgressPreference
    from compute_ops.core.state.deletion_types import DeleteBudget
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Tries:
    """The writer, the proven account and the one target being destroyed."""

    port: DeletionPort
    access: StateAccess
    owner: WriterLock
    proof: VerifiedAccount
    target: Target
    budget: DeleteBudget | None
    sleep: Callable[[float], None]
    progress: ProgressPreference | None = None
    # A resumed deletion guards a fresh volume even once its cleanup is settled.
    resumed: bool = False

    def decision(self) -> Decision:
        """Take the latest stamp, since every earlier step moved it."""
        stamp = local_evidence(self.owner.root).observed
        return Decision(stamp, self.proof, self.access.clock())

    def fresh(self, delete_id: str) -> Deletion:
        """Read the deletion's current budget and outcome."""
        with installation(self.owner.root) as tree, snapshot(tree) as db:
            return deletion(db, delete_id)

    def unseen(self) -> UnseenInstance | None:
        """Read whether the target is an instance no read has shown yet."""
        with installation(self.owner.root) as tree, snapshot(tree) as db:
            return unseen_instance(db, self.target.identity, self.target.kind)

    def release(self, op_id: str) -> None:
        """Release the execution lock if settlement did not already."""
        if self.owner.activity.current == op_id:
            finish(self.owner, op_id)

    def refreshed(self, check: TargetCheck) -> TargetCheck:
        """Look again, keeping the answer's binding; absence needs a listing."""
        presence = self.port.observe(self.target)
        if presence is Presence.ABSENT:
            presence = self.port.observe(self.target, inventory=True)
        return replace(
            known(self.target, presence), interactive_at=check.interactive_at
        )

    def listing(self) -> TargetCheck:
        """Look the target up in a complete listing after a not-found reply."""
        presence = self.port.observe(self.target, inventory=True)
        return TargetCheck(self.target.identity, self.target.kind, presence)

    def attempt(self, intent: Deletion, check: TargetCheck) -> Sent:
        """Charge one try, send once, then settle exactly what came back."""
        if self.resumed or intent.spent:  # A first explicit try was checked before.
            root, only = self.owner.root, not self.resumed
            require_free(root, self.port, self.target, unsettled_only=only)
        spent = debit(self.owner, self.decision(), intent, check)
        sent = self.port.send(self.target)
        if sent.reply is Reply.NOT_FOUND:
            sent = replace(sent, listing=self.listing())
        report = DeleteReport(sent.reply, sent.listing)
        settle(self.owner, self.decision(), Receipt(spent, report))
        return sent
