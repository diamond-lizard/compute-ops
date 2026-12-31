#!/usr/bin/env python3
# Verify account checks across paid creation stages with make pytest.
"""A valid account for another provider cannot continue a fresh-volume rental."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, prepared
from cleanup_support import fresh_disk
from deletion_support import DISK
from state_support import ACCOUNT, SECOND, observed

from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.bindings import bind
from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import record_dispatch
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path


def test_other_bound_provider_cannot_continue_rental(tmp_path: Path) -> None:
    ledger, disk = fresh_disk(tmp_path)
    with ledger.write() as db:
        bind(db, SECOND)
    before = observed(ledger.path)
    request = prepared(INSTANCE)
    with (
        pytest.raises(StateError, match="verified provider"),
        change(ledger.path, ledger.owner, before, SECOND) as db,
    ):
        record_dispatch(OperationIds(db, disk.op_id), SECOND, request, 3)
    assert observed(ledger.path) == before
    with snapshot(ledger.path) as db:
        assert not unresolved(db)
        assert not db.execute("SELECT 1 FROM instance_terms").fetchall()
        assert read_attempt(db, disk.attempt_id).result_id == DISK.identity.native_id
        assert recorded(db, DISK.identity, DISK.kind) is not None
        assert cleanup_state(db, disk.op_id).volume_policy == "conditional"
    with ledger.write() as db:
        sent = record_dispatch(OperationIds(db, disk.op_id), ACCOUNT, request, 4)
    assert sent.provider == ACCOUNT.provider
    assert sent.label == f"{FRESH.prefix}_{sent.attempt_id[-8:]}"


def test_dispatch_rechecks_account_identity_even_in_valid_transaction(
    tmp_path: Path,
) -> None:
    ledger, disk = fresh_disk(tmp_path)
    before = observed(ledger.path)
    wrong = replace(ACCOUNT, account_id="changed")
    with pytest.raises(StateError, match="mismatch"), ledger.write() as db:
        record_dispatch(OperationIds(db, disk.op_id), wrong, prepared(INSTANCE), 3)
    assert observed(ledger.path) == before
    with snapshot(ledger.path) as db:
        assert not unresolved(db)
