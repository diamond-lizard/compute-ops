#!/usr/bin/env python3
# Check interrupted startup and retained work with make pytest.
"""Recovery must use committed facts only, never new probes or replacement creates."""

from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from attempt_support import FRESH, INSTANCE, prepared
from cleanup_support import cleanup, fresh_disk, interrupted
from deletion_support import DISK, LIVE, Ledger
from startup_support import startup
from state_support import ACCOUNT, SECOND, observed

from compute_ops.core.state.cleanup import recover_rental
from compute_ops.core.state.cleanup_intent import authorize_cleanup
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.readiness import readiness
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_recovery_completes_proven_readiness_without_cleanup(tmp_path: Path) -> None:
    run = startup(tmp_path)
    run.ssh()
    run.pin()
    ledger, op_id = interrupted(run)
    after = observed(run.path)
    with ledger.write() as db:
        recover_rental(db, ACCOUNT, op_id, 9)
    assert observed(run.path) == after
    with snapshot(run.path) as db:
        assert readiness(db, run.attempt_id).completed_at == 8
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, op_id, LIVE)


def test_missing_mount_proof_is_not_rechecked_or_assumed(tmp_path: Path) -> None:
    run = startup(tmp_path, FRESH)
    run.ssh()
    run.pin()
    ledger, op_id = interrupted(run)
    with snapshot(run.path) as db:
        assert readiness(db, run.attempt_id).completed_at is None
    assert cleanup(ledger, op_id, LIVE).identity == LIVE.identity


def test_crash_before_compute_allows_only_disk_cleanup(tmp_path: Path) -> None:
    ledger, disk = fresh_disk(tmp_path)
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, disk.op_id, DISK)
    with ledger.write() as db:
        recover_rental(db, ACCOUNT, disk.op_id, 3)
    with snapshot(ledger.path) as db:
        assert cleanup_state(db, disk.op_id).instance is None
    with pytest.raises(StateError), ledger.write() as db:
        record_dispatch(OperationIds(db, disk.op_id), ACCOUNT, prepared(INSTANCE), 4)
    assert cleanup(ledger, disk.op_id, DISK).identity == DISK.identity


def test_no_cleanup_under_another_account_or_installation(tmp_path: Path) -> None:
    ledger, op_id = interrupted(startup(tmp_path, FRESH))
    with pytest.raises(StateError, match="provider"), ledger.write() as db:
        authorize_cleanup(db, SECOND, op_id, LIVE, 9)
    with connection(ledger.path, ledger.owner) as db:
        db.execute("UPDATE installation SET installation_id = ?", (uuid4().hex,))
    with pytest.raises(StateError, match="authority"):
        cleanup(ledger, op_id, LIVE)


def test_explicit_deletion_already_owns_target(tmp_path: Path) -> None:
    run = startup(tmp_path)
    ledger = Ledger(run.path, run.owner)
    existing = ledger.authorize(LIVE)
    _, op_id = interrupted(run)
    with pytest.raises(StateError, match="other pending"):
        cleanup(ledger, op_id, LIVE)
    assert ledger.read(existing) == existing


def test_interrupted_rate_wait_preserves_fresh_volume_cleanup(tmp_path: Path) -> None:
    ledger, disk = fresh_disk(tmp_path)
    with ledger.write() as db:
        request = prepared(INSTANCE)
        sent = record_dispatch(OperationIds(db, disk.op_id), ACCOUNT, request, 3)
    with ledger.write() as db:
        window = reject(db, ACCOUNT, sent.attempt_id, Rejection.RATE_LIMIT, 4)
    assert window is not None
    with ledger.write() as db:
        recover_rental(db, ACCOUNT, disk.op_id, 5)
    assert cleanup(ledger, disk.op_id, DISK).identity == DISK.identity
