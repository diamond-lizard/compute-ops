#!/usr/bin/env python3
# Build real lock-backed operation scenarios with make pytest.
"""Only disposable installations and scripted provider observations."""

import fcntl
from contextlib import contextmanager
from typing import TYPE_CHECKING

from attempt_support import INSTANCE, POLICY, VOLUME, prepared
from deletion_support import LIVE
from state_support import ACCOUNT

from vast_engine.state.attempts import Attempt
from vast_engine.state.database import change
from vast_engine.state.delete_intent import Consent
from vast_engine.state.deletion_types import DeleteBudget
from vast_engine.state.deletions import Deletion
from vast_engine.state.installation import installation
from vast_engine.state.operation_ids import lock_name
from vast_engine.state.operation_write import Decision
from vast_engine.state.operations import RentalStart, begin
from vast_engine.state.snapshots import local_evidence

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator
    from pathlib import Path

    from vast_engine.state.locks import WriterLock
    from vast_engine.state.rental import Rental


def decision(owner: WriterLock, at: int) -> Decision:
    """Capture the latest stamp after the previous local handles have closed."""
    return Decision(local_evidence(owner.root).observed, ACCOUNT, at)


def start(owner: WriterLock, policy: Rental = POLICY) -> Attempt:
    """Publish and retain the first rental execution."""
    quote = VOLUME if policy.attachment else INSTANCE
    result = begin(owner, decision(owner, 1), RentalStart(policy, prepared(quote)))
    assert isinstance(result, Attempt)
    return result


def destroy(owner: WriterLock) -> Deletion:
    """Record a separate explicit one-try deletion."""
    request = Consent(LIVE, DeleteBudget(1, 30), confirmed=True)
    result = begin(owner, decision(owner, 10), request)
    assert isinstance(result, Deletion)
    return result


@contextmanager
def update(owner: WriterLock) -> Iterator[sqlite3.Connection]:
    """Open a fresh transaction under the same writer between dispatches."""
    expected = local_evidence(owner.root).observed
    with (
        installation(owner.root, owner) as tree,
        change(tree.path, tree, expected, ACCOUNT) as db,
    ):
        yield db


def object_path(root: Path, op_id: str) -> Path:
    """Return the operation file for an independent kernel lock check."""
    return root / "active" / "operations" / lock_name(op_id)


def busy(root: Path, op_id: str) -> bool:
    """Probe the real object without creating files or impersonating its owner."""
    with object_path(root, op_id).open("rb") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False
