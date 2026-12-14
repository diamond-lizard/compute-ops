#!/usr/bin/env python3
# Supply real writer scopes and isolated recovery evidence for make pytest.
"""Exercise the public transaction boundaries without sending provider requests."""

from dataclasses import replace
from pathlib import Path

from installation_support import install
from operation_support import decision

from vast_engine.state.connections import connection
from vast_engine.state.database import snapshot
from vast_engine.state.delete_evidence import DeleteReport, Reply
from vast_engine.state.delete_intent import Consent
from vast_engine.state.deletion_types import DeleteBudget, TargetCheck
from vast_engine.state.deletions import Deletion, deletion
from vast_engine.state.installation import installation
from vast_engine.state.locks import WriterLock, writer
from vast_engine.state.operation_effects import Receipt
from vast_engine.state.operation_handoff import debit, settle
from vast_engine.state.operations import begin
from vast_engine.state.recovery import RestoreReceipt
from vast_engine.state.restoration import stage_recovery


def restored(root: Path) -> None:
    """Install a disposable database with mandatory recovery still active."""
    first = install(root)
    with (
        writer(root) as owner,
        installation(root, owner, exclusive=True) as tree,
        connection(tree.path, tree) as db,
    ):
        stage_recovery(db, first, RestoreReceipt("copy", 100))


def approve(owner: WriterLock, target: TargetCheck) -> tuple[Deletion, TargetCheck]:
    """Commit interactive consent for a live target with two available tries."""
    choice = decision(owner, 101)
    live = replace(target, interactive_at=choice.expected)
    request = Consent(live, DeleteBudget(2, 30), confirmed=True)
    intent = begin(owner, choice, request)
    assert isinstance(intent, Deletion)
    return intent, live


def read(root: Path, intent: Deletion) -> Deletion:
    """Read back the original instruction and its actual spent budget."""
    with installation(root) as tree, snapshot(tree.path) as db:
        return deletion(db, intent.delete_id)


def actions(root: Path) -> list[str]:
    """Inspect actual audit order, including any unintended debits."""
    with installation(root) as tree, snapshot(tree.path) as db:
        rows = db.execute("SELECT action FROM restoration_action ORDER BY revision")
        return [row[0] for row in rows]


def refused(owner: WriterLock, intent: Deletion, live: TargetCheck) -> Deletion:
    """Record a definitive refusal so no try remains in flight."""
    charge = debit(owner, decision(owner, 102), intent, live)
    settle(owner, decision(owner, 103), Receipt(charge, DeleteReport(Reply.REFUSED)))
    remaining = read(owner.root, intent)
    assert remaining.remaining == 1
    assert not remaining.in_flight
    return remaining
