#!/usr/bin/env python3
# Exercise rollback and loss of an archive receipt with make pytest.
"""Kill only a disposable child at a deterministic SQLite transfer boundary."""

import multiprocessing
import os
import sqlite3
from typing import TYPE_CHECKING, Final

import pytest
from deletion_support import Ledger, empty_ledger
from history_support import refused, transfer
from state_support import observed

from compute_ops.core.state.attempts import AttemptStatus, read_attempt
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot, verify_integrity
from compute_ops.core.state.history import ArchiveError, archive, archived_at
from compute_ops.core.state.history_eligibility import candidates

if TYPE_CHECKING:
    from pathlib import Path

_BEFORE: Final = 71
_AFTER: Final = 72


def _exit_at_boundary(ledger: Ledger, op_id: str, boundary: int) -> None:
    """Terminate before the first populated removal or just after COMMIT."""
    expected = observed(ledger.path)
    with connection(ledger.path, ledger.owner) as db:
        if boundary == _BEFORE:
            db.create_function("stop_now", 0, lambda: os._exit(_BEFORE))
            db.execute(
                "CREATE TEMP TRIGGER cut BEFORE DELETE ON instance_terms "
                "WHEN EXISTS (SELECT 1 FROM history_instance_terms "
                "WHERE attempt_id = OLD.attempt_id) BEGIN SELECT stop_now(); END",
            )
        archive(db, expected, op_id, 50)
        os._exit(_AFTER)


@pytest.mark.parametrize("boundary", [_BEFORE, _AFTER])
def test_resume_after_loss_of_writer(tmp_path: Path, boundary: int) -> None:
    ledger = empty_ledger(tmp_path)
    old = refused(ledger)
    before = observed(ledger.path)
    child = multiprocessing.get_context("spawn").Process(
        target=_exit_at_boundary,
        args=(ledger, old.op_id, boundary),
    )
    child.start()
    child.join(timeout=15)
    if child.is_alive():
        child.kill()
        child.join()
        pytest.fail("Archive child did not reach the selected boundary")
    assert child.exitcode == boundary
    with snapshot(ledger.path) as db:
        verify_integrity(db)
        if boundary == _BEFORE:
            assert archived_at(db, old.op_id) is None
            assert read_attempt(db, old.attempt_id) == old
        else:
            assert archived_at(db, old.op_id) == 50
            assert not candidates(db)
    assert transfer(ledger, old.op_id, 60) == (60 if boundary == _BEFORE else 50)
    assert observed(ledger.path).revision == before.revision + 1
    with snapshot(ledger.path) as db:
        verify_integrity(db)
        assert db.execute("SELECT count(*) FROM history_attempt").fetchone() == (1,)
        assert not db.execute("SELECT 1 FROM operation").fetchall()


def test_failed_removal_keeps_the_terminal_outcome(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    old = refused(ledger)
    before = observed(ledger.path)
    with connection(ledger.path, ledger.owner) as db:
        db.execute(
            "CREATE TEMP TRIGGER fail BEFORE DELETE ON operation "
            "BEGIN SELECT RAISE(ABORT, 'maintenance failed'); END",
        )
        with pytest.raises(ArchiveError, match="maintenance") as caught:
            archive(db, before, old.op_id, 30)
        assert isinstance(caught.value.__cause__, sqlite3.IntegrityError)
    assert observed(ledger.path) == before
    with snapshot(ledger.path) as db:
        assert read_attempt(db, old.attempt_id).status is AttemptStatus.ABANDONED
        assert archived_at(db, old.op_id) is None
        assert candidates(db) == (old.op_id,)
    assert transfer(ledger, old.op_id) == 50
