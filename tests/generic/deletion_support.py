#!/usr/bin/env python3
# Exercise real short SQLite transactions for each simulated delete step.
"""Disposable deletion scenarios with no network or external resource access."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from startup_support import INSTANCE_ID, VOLUME_ID
from state_support import ACCOUNT, PrivateWriter, new_id, observed, owned, staged

from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.delete_evidence import Debit, DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent, authorize_delete
from compute_ops.core.state.delete_resolution import observe_absence
from compute_ops.core.state.delete_results import record_reply
from compute_ops.core.state.delete_tries import charge_try
from compute_ops.core.state.deletion_types import DeleteBudget, Presence, TargetCheck
from compute_ops.core.state.deletions import Deletion, deletion
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from contextlib import AbstractContextManager
    from pathlib import Path

LIVE: Final = TargetCheck(INSTANCE_ID, ResourceKind.INSTANCE, Presence.LIVE)
DISK: Final = TargetCheck(VOLUME_ID, ResourceKind.VOLUME, Presence.LIVE)


@dataclass(frozen=True, slots=True)
class Ledger:
    """Reopen the same database between authorization, charge and observation."""

    path: Path
    owner: PrivateWriter

    def write(self) -> AbstractContextManager[sqlite3.Connection]:
        """Use a fresh snapshot even for a recovery step."""
        return change(self.path, self.owner, observed(self.path), ACCOUNT)

    def authorize(self, target: TargetCheck, limit: int = 3) -> Deletion:
        """Record explicit consent for one live target."""
        consent = Consent(target, DeleteBudget(limit, 30), confirmed=True)
        with self.write() as db:
            return authorize_delete(new_id(db), ACCOUNT, consent, 10)

    def read(self, intent: Deletion) -> Deletion:
        """Load the durable instruction and its consumed budget."""
        with snapshot(self.path) as db:
            return deletion(db, intent.delete_id)

    def charge(self, intent: Deletion, target: TargetCheck) -> Debit:
        """Consume one try without sending a request."""
        with self.write() as db:
            return charge_try(owned(db), ACCOUNT, intent, target, 20)

    def reply(
        self,
        debit: Debit,
        reply: Reply,
        listing: TargetCheck | None = None,
    ) -> None:
        """Record a simulated provider response separately from the debit."""
        with self.write() as db:
            record_reply(owned(db), ACCOUNT, debit, DeleteReport(reply, listing), 30)

    def deleted(self, debit: Debit, target: TargetCheck) -> None:
        """Acknowledge a delete; an instance then needs a listing without it."""
        self.reply(debit, Reply.DELETED)
        if target.kind is not ResourceKind.INSTANCE:
            return
        gone = replace(target, presence=Presence.ABSENT, negative=None)
        with self.write() as db:
            observe_absence(owned(db), ACCOUNT, gone, 31)


def empty_ledger(directory: Path) -> Ledger:
    """Return a bound but empty installation."""
    path, owner, _ = staged(directory)
    return Ledger(path, owner)
