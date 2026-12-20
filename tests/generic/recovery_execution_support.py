#!/usr/bin/env python3
# Supply real writer scopes and isolated recovery evidence for make pytest.
"""Exercise the public transaction boundaries without sending provider requests."""

from dataclasses import replace
from typing import TYPE_CHECKING

from installation_support import install, restore_copy
from operation_support import decision

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import DeleteReport, Reply
from compute_ops.core.state.delete_intent import Consent
from compute_ops.core.state.deletion_types import DeleteBudget, TargetCheck
from compute_ops.core.state.deletions import Deletion, deletion
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_effects import Receipt
from compute_ops.core.state.operation_handoff import debit, settle
from compute_ops.core.state.operations import begin

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock


def restored(root: Path) -> None:
    """Install a disposable database with mandatory recovery still active."""
    first = install(root)
    restore_copy(root, first)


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
    with installation(root) as tree, snapshot(tree) as db:
        return deletion(db, intent.delete_id)


def actions(root: Path) -> list[str]:
    """Inspect actual audit order, including any unintended debits."""
    with installation(root) as tree, snapshot(tree) as db:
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
