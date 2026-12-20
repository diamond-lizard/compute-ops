#!/usr/bin/env python3
# Verify operational evidence stays available until settlement with make pytest.
"""History is local maintenance, never a workaround for unfinished obligations."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import INSTANCE, POLICY, prepared
from cleanup_support import interrupted, possible_instance
from deletion_support import DISK, empty_ledger
from history_support import refused, transfer
from startup_support import startup
from state_support import ACCOUNT, new_id, observed, owned

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.delete_resolution import observe_absence
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.history import ArchiveError, archive, archived_at
from compute_ops.core.state.history_eligibility import candidates
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path


def test_live_records_block_terminal_transfer(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    run.pin()
    ledger, op_id = interrupted(run)
    with pytest.raises(ArchiveError):
        transfer(ledger, op_id)
    with snapshot(ledger.path) as db:
        assert not candidates(db)
        assert archived_at(db, op_id) is None
        assert db.execute("SELECT native_id FROM resource").fetchone() == ("0009",)


def test_uncertainty_prevents_transfer_of_both_attempts(tmp_path: Path) -> None:
    ledger, pending = possible_instance(tmp_path)
    with pytest.raises(ArchiveError):
        transfer(ledger, pending.op_id)
    with snapshot(ledger.path) as db:
        assert unresolved(db) == (pending.attempt_id,)
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (2,)


def test_exhausted_uncertain_delete_then_stale_marker_require_forget(
    tmp_path: Path,
) -> None:
    ledger = empty_ledger(tmp_path)
    intent = ledger.authorize(DISK, 1)
    ledger.reply(ledger.charge(intent, DISK), Reply.UNKNOWN)
    with pytest.raises(ArchiveError):
        transfer(ledger, intent.op_id)
    gone = replace(DISK, presence=Presence.ABSENT)
    with ledger.write() as db:
        observe_absence(owned(db), ACCOUNT, gone, 40)
    with pytest.raises(ArchiveError):
        transfer(ledger, intent.op_id)
    with ledger.write() as db:
        observe_absence(owned(db), ACCOUNT, gone, 41, forget_confirmed=True)
    assert transfer(ledger, intent.op_id) == 50


def test_retry_wait_and_uncommitted_outcome_are_ineligible(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        attempt = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
    original = observed(ledger.path)
    with ledger.write() as db:
        reject(db, ACCOUNT, attempt.attempt_id, Rejection.RATE_LIMIT, 2)
        with pytest.raises(ArchiveError, match="Commit terminal"):
            archive(db, original, attempt.op_id, 3)
    with pytest.raises(ArchiveError):
        transfer(ledger, attempt.op_id)


def test_recheck_stale_snapshot_and_unknown_id(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    before = observed(ledger.path)
    attempt = refused(ledger)
    with connection(ledger.path, ledger.owner) as db, pytest.raises(ArchiveError):
        archive(db, before, attempt.op_id, 4)
    with pytest.raises(ArchiveError):
        transfer(ledger, "missing")
    with snapshot(ledger.path) as db:
        assert candidates(db) == (attempt.op_id,)
