#!/usr/bin/env python3
# Check archived evidence, a failed upgrade and a modified version 1 source.
"""The production step runs under a real writer on disposable databases."""

import sqlite3
from contextlib import closing
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import EMPTY_PINS, FRESH
from cleanup_support import cleanup, interrupted
from deletion_support import DISK, LIVE
from history_support import transfer
from sighting_support import downgrade, stored
from startup_support import startup
from state_support import ACCOUNT

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.connections import connection
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.migration_atomic import migrate_atomic
from compute_ops.core.state.removal import pending_disposal, retire_slot
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sighting_migration import SIGHTING_STEP, read_v1
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    from pathlib import Path

    from startup_support import Startup

    from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence
    from compute_ops.core.state.migration_atomic import MigrationStep


def _previewed(run: Startup) -> SnapshotEvidence:
    with connection(run.path) as db, atomic(db, write=False):
        return read_v1(db)


def _migrate(
    run: Startup, preview: SnapshotEvidence, step: MigrationStep = SIGHTING_STEP
) -> None:
    with connection(run.path, run.owner) as db:
        migrate_atomic(db, step, preview)


def _upgraded(run: Startup) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    with connection(run.path) as db, atomic(db, write=False):
        capture(db)
        return stored(db), stored(db, "history_")


def test_evidence_in_archived_rows_is_copied_beside_them(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    run.ssh()
    run.pin()
    ledger, op_id = interrupted(run)
    for target in (LIVE, DISK):
        intent = cleanup(ledger, op_id, target)
        ledger.reply(ledger.charge(intent, target), Reply.DELETED)
    with connection(run.path) as db, atomic(db, write=False):
        disposal = pending_disposal(db, LIVE.identity)
    assert disposal is not None
    with ledger.write() as db:
        retire_slot(db, ACCOUNT, disposal, EMPTY_PINS)
    transfer(ledger, op_id)
    downgrade(run.path)
    _migrate(run, _previewed(run))
    live, archived = _upgraded(run)
    assert (live, [native for _, native in archived]) == ([], ["0009"])


def test_a_failed_upgrade_leaves_version_1_usable(tmp_path: Path) -> None:
    run = startup(tmp_path)
    downgrade(run.path)
    before = _previewed(run)

    def fails(db: sqlite3.Connection) -> None:
        SIGHTING_STEP.transform(db)
        message = "stopped before commit"
        raise StateError(message)

    with pytest.raises(StateError, match="stopped before commit"):
        _migrate(run, before, replace(SIGHTING_STEP, transform=fails))
    assert _previewed(run) == before
    _migrate(run, before)
    assert [native for _, native in _upgraded(run)[0]] == ["0009"]


def test_a_modified_version_1_database_is_not_admitted(tmp_path: Path) -> None:
    run = startup(tmp_path)
    downgrade(run.path)
    with closing(sqlite3.connect(run.path, autocommit=True)) as db:
        db.execute("CREATE TABLE extra (note TEXT)")
    with pytest.raises(StateError, match="unmodified version 1"):
        _previewed(run)
