#!/usr/bin/env python3
# Check late identification during fresh-volume cleanup with make pytest.
"""A negative label check is not a permanent absence or a substitute instance ID."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from attempt_support import identified
from cleanup_support import cleanup, possible_instance, rechecked
from deletion_support import DISK, LIVE
from state_support import ACCOUNT, observed

from compute_ops.core.state.cleanup_state import cleanup_state
from compute_ops.core.state.confirmation import record_result
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.resources import Provenance
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved

if TYPE_CHECKING:
    from pathlib import Path


def test_each_volume_try_needs_fresh_evidence_and_cannot_target_occupant(
    tmp_path: Path,
) -> None:
    ledger, sent = possible_instance(tmp_path)
    with pytest.raises(StateError, match="label"):
        cleanup(ledger, sent.op_id, DISK)
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, sent.op_id, LIVE)
    first = cleanup(ledger, sent.op_id, rechecked(ledger, sent))
    checked = rechecked(ledger, sent)
    assert checked.negative is not None
    wrong = replace(checked, negative=replace(checked.negative, label="unrelated"))
    with pytest.raises(StateError, match="label"):
        ledger.charge(first, wrong)
    ledger.reply(ledger.charge(first, checked), Reply.IN_USE)
    with pytest.raises(StateError, match="label"):
        ledger.charge(ledger.read(first), checked)
    assert ledger.read(first).remaining == 2


def test_late_instance_preempts_an_existing_disk_marker(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    disk = cleanup(ledger, sent.op_id, rechecked(ledger, sent))
    ledger.reply(ledger.charge(disk, rechecked(ledger, sent)), Reply.IN_USE)
    result = identified(sent, LIVE.identity.native_id, 31)
    late = replace(result, provenance=Provenance.RECOVERED)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, late)
    with pytest.raises(StateError, match="eligible"):
        ledger.charge(ledger.read(disk), rechecked(ledger, sent))
    instance = cleanup(ledger, sent.op_id, LIVE)
    ledger.reply(ledger.charge(instance, LIVE), Reply.DELETED)
    resumed = cleanup(ledger, sent.op_id, DISK)
    assert resumed.delete_id == disk.delete_id
    assert resumed.remaining == 2
    ledger.reply(ledger.charge(resumed, DISK), Reply.DELETED)
    with snapshot(ledger.path) as db:
        assert cleanup_state(db, sent.op_id).policy == "settled"
        assert not unresolved(db)


def test_volume_success_does_not_settle_the_instance_attempt(tmp_path: Path) -> None:
    ledger, sent = possible_instance(tmp_path)
    disk = cleanup(ledger, sent.op_id, rechecked(ledger, sent))
    ledger.reply(ledger.charge(disk, rechecked(ledger, sent)), Reply.DELETED)
    with snapshot(ledger.path) as db:
        work = cleanup_state(db, sent.op_id)
        assert work.volume is not None
        assert work.volume.gone
        assert unresolved(db) == (sent.attempt_id,)
    result = identified(sent, LIVE.identity.native_id, 31)
    with pytest.raises(StateError, match="Late"):
        record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, result)
    late = replace(result, provenance=Provenance.RECOVERED)
    record_result(ledger.path, ledger.owner, observed(ledger.path), ACCOUNT, late)
    instance = cleanup(ledger, sent.op_id, LIVE)
    ledger.reply(ledger.charge(instance, LIVE), Reply.DELETED)
    with pytest.raises(StateError, match="eligible"):
        cleanup(ledger, sent.op_id, DISK)
