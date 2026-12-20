#!/usr/bin/env python3
# Check live-only access and operation identity collisions with make pytest.
"""Exercise data access boundaries without depending on query planner wording."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY, prepared
from deletion_support import DISK, empty_ledger
from history_support import refused, transfer
from state_support import ACCOUNT, new_id, observed

from compute_ops.core.state import release_evidence as releases
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletions import pending_for
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.history import ArchiveError, archived_at
from compute_ops.core.state.history_eligibility import candidates
from compute_ops.core.state.release_evidence import released_label
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.core.state.volume_risk import require_reusable

if TYPE_CHECKING:
    from pathlib import Path


def _deny_history_reads(
    action: int,
    table: str | None,
    _column: str | None,
    _database: str | None,
    _source: str | None,
) -> int:
    """Make even one historical table read observable during routine selection."""
    if action == sqlite3.SQLITE_READ and table and table.startswith("history_"):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


def test_operational_queries_do_not_read_history(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    old = refused(ledger)
    transfer(ledger, old.op_id)
    next_attempt = refused(ledger)
    with snapshot(ledger.path) as db:
        db.set_authorizer(_deny_history_reads)
        with pytest.raises(sqlite3.DatabaseError):
            archived_at(db, old.op_id)
        assert candidates(db) == (next_attempt.op_id,)
        assert not unresolved(db)
        assert pending_for(db, DISK) is None
        assert released_label(db, ACCOUNT.provider, DISK.kind, old.label) is None
        require_reusable(db, DISK.identity)


def test_conflicting_copy_is_not_overwritten(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    old = refused(ledger)
    with ledger.write() as db:
        db.execute("INSERT INTO history_operation SELECT 40, o.* FROM operation o")
    before = observed(ledger.path)
    with pytest.raises(ArchiveError):
        transfer(ledger, old.op_id)
    assert observed(ledger.path) == before
    with snapshot(ledger.path) as db:
        assert archived_at(db, old.op_id) == 40
        assert candidates(db) == (old.op_id,)


def test_released_label_remains_discoverable_after_transfer(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        sent = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    reason = releases.ReleaseReason.SETTLEMENT
    answer = releases.Settlement(
        sent.attempt_id, INSTANCE.kind, sent.label, negative=True, decision=reason
    )
    with ledger.write() as db:
        release_attempt(db, ACCOUNT, answer, 3)
    transfer(ledger, sent.op_id)
    provider = ACCOUNT.provider
    with snapshot(ledger.path) as db:
        found = releases.released_label(db, provider, INSTANCE.kind, sent.label)
        assert found == releases.Release(sent.attempt_id, 3, reason)
        assert releases.released_label(db, provider, DISK.kind, sent.label) is None
        partial = releases.released_label(db, provider, INSTANCE.kind, sent.label[1:])
        assert partial is None
