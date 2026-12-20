#!/usr/bin/env python3
# Exercise historical transfer against disposable, writer-owned SQLite databases.
"""Create committed terminal evidence independently of later maintenance."""

from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY, prepared
from state_support import ACCOUNT, new_id, observed

from compute_ops.core.state.attempts import Attempt, AttemptStatus, read_attempt
from compute_ops.core.state.connections import connection
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.history import archive
from compute_ops.core.state.rejections import Rejection, reject

if TYPE_CHECKING:
    from deletion_support import Ledger


def refused(ledger: Ledger) -> Attempt:
    """Preserve one terminal rental with a proven rejection and its exact terms."""
    with ledger.write() as db:
        attempt = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    with ledger.write() as db:
        reject(db, ACCOUNT, attempt.attempt_id, Rejection.REFUSED, 2)
        terminal = read_attempt(db, attempt.attempt_id)
    assert terminal.status is AttemptStatus.ABANDONED
    return terminal


def transfer(ledger: Ledger, op_id: str, at: int = 50) -> int:
    """Use a fresh snapshot on every call, including after losing the receipt."""
    expected = observed(ledger.path)
    with connection(ledger.path, ledger.owner) as db:
        return archive(db, expected, op_id, at)
