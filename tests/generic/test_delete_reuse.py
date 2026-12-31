#!/usr/bin/env python3
# Check volume safety across operations and retries with make pytest.
"""Unresolved effects and fresh storage must both prevent unsafe attachment."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH, INSTANCE, MOUNT, POLICY, VOLUME, identified, prepared
from deletion_support import DISK, LIVE, empty_ledger
from state_support import ACCOUNT, SECOND, new_id, observed

from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.dispatch import record_dispatch, start_rental
from compute_ops.core.state.operation_ids import OperationIds
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.retry import retry_wait
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.volume_risk import require_reusable
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


def test_earlier_uncertainty_survives_newer_refusals(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    first = ledger.authorize(DISK, 1)
    ledger.reply(ledger.charge(first, DISK), Reply.UNKNOWN)
    newer = ledger.authorize(DISK, 1)
    ledger.reply(ledger.charge(newer, DISK), Reply.REFUSED)
    with snapshot(ledger.path) as db:
        with pytest.raises(StateError, match="deletion"):
            require_reusable(db, DISK.identity)
        require_reusable(db, ResourceId(SECOND.provider, DISK.identity.native_id))
    final = ledger.authorize(DISK, 1)
    ledger.reply(ledger.charge(final, DISK), Reply.DELETED)
    assert ledger.read(first).resolved_at is not None
    with snapshot(ledger.path) as db:
        require_reusable(db, DISK.identity)
        sql = "SELECT count(*) FROM delete_try WHERE effect_resolved_at IS NULL"
        assert db.execute(sql).fetchone() == (0,)


def test_existing_volume_rechecked_on_rate_retry(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    policy = replace(POLICY, attachment=replace(MOUNT, existing=DISK.identity))
    with ledger.write() as db:
        original = start_rental(new_id(db), ACCOUNT, policy, prepared(INSTANCE), 1)
    with ledger.write() as db:
        key = original.attempt_id
        window = reject(db, ACCOUNT, key, Rejection.RATE_LIMIT, 2)
    assert window is not None
    intent = ledger.authorize(DISK, 1)
    with pytest.raises(StateError, match="deletion"), ledger.write() as db:
        retry_wait(db, ACCOUNT, key, (window, prepared(INSTANCE)), 3)
    ledger.reply(ledger.charge(intent, DISK), Reply.REFUSED)
    ledger.authorize(replace(LIVE, identity=DISK.identity))
    with ledger.write() as db:
        assert retry_wait(db, ACCOUNT, key, (window, prepared(INSTANCE)), 4) is not None


def test_fresh_volume_is_reserved_before_any_delete_marker(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        sent = start_rental(new_id(db), ACCOUNT, FRESH, prepared(VOLUME), 1)
    result = identified(sent, DISK.identity.native_id, 2)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, result)
    with snapshot(ledger.path) as db, pytest.raises(StateError, match="reserved"):
        require_reusable(db, DISK.identity)
    with ledger.write() as db:
        request = prepared(INSTANCE)
        instance = record_dispatch(OperationIds(db, sent.op_id), ACCOUNT, request, 3)
    with ledger.write() as db:
        reject(db, ACCOUNT, instance.attempt_id, Rejection.REFUSED, 4)
    with snapshot(ledger.path) as db, pytest.raises(StateError, match="reserved"):
        require_reusable(db, DISK.identity, rental_id=sent.op_id)


def test_rate_wait_keeps_fresh_volume_for_its_own_rental(tmp_path: Path) -> None:
    ledger = empty_ledger(tmp_path)
    with ledger.write() as db:
        sent = start_rental(new_id(db), ACCOUNT, FRESH, prepared(VOLUME), 1)
    result = identified(sent, DISK.identity.native_id, 2)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, result)
    with ledger.write() as db:
        request = prepared(INSTANCE)
        instance = record_dispatch(OperationIds(db, sent.op_id), ACCOUNT, request, 3)
    with ledger.write() as db:
        window = reject(db, ACCOUNT, instance.attempt_id, Rejection.RATE_LIMIT, 4)
    assert window is not None
    with snapshot(ledger.path) as db:
        require_reusable(db, DISK.identity, rental_id=sent.op_id)
        with pytest.raises(StateError, match="reserved"):
            require_reusable(db, DISK.identity)
