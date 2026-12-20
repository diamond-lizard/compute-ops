#!/usr/bin/env python3
# Check guarded single-transaction steps of the executing operation.
"""A step is one stamped transaction; a failure or a stale decision writes nothing."""

from typing import TYPE_CHECKING

import pytest
from deletion_support import LIVE
from installation_support import install
from operation_support import busy, decision, start, update
from recovery_execution_support import actions, approve, restored
from state_support import ACCOUNT

from compute_ops.core.state.attempts import AttemptStatus, mark_unclear, read_attempt
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_steps import step
from compute_ops.core.state.recovery_progress import Action, Resolution
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.locks import WriterLock


def abort_midway(owner: WriterLock, sent: Attempt) -> None:
    with step(owner, decision(owner, 2), sent.op_id) as db:
        mark_unclear(db, ACCOUNT, sent.attempt_id, 2)
        raise ZeroDivisionError


def test_step_commits_one_transaction_and_keeps_the_lock(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        before = local_evidence(tmp_path).observed
        with step(owner, decision(owner, 2), sent.op_id) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 2)
        after = local_evidence(tmp_path).observed
        assert after.revision == before.revision + 1
        assert busy(tmp_path, sent.op_id)


def test_failed_step_rolls_back_and_keeps_the_lock(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        before = local_evidence(tmp_path).observed
        with pytest.raises(ZeroDivisionError):
            abort_midway(owner, sent)
        assert local_evidence(tmp_path).observed == before
        assert busy(tmp_path, sent.op_id)


def test_stale_stamp_is_refused_without_writing(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        stale = decision(owner, 2)
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 2)
        with (
            pytest.raises(StateError, match="Stale"),
            step(owner, stale, sent.op_id),
        ):
            pytest.fail("a stale decision must not reach the transaction")
        with installation(owner.root, owner) as tree, snapshot(tree) as db:
            assert read_attempt(db, sent.attempt_id).status is AttemptStatus.UNCLEAR


def test_recovery_step_needs_and_records_its_audit(tmp_path: Path) -> None:
    restored(tmp_path)
    audit = Resolution(
        action=Action.RETAIN,
        kind=ResourceKind.INSTANCE,
        native_id=LIVE.identity.native_id,
        at=102,
    )
    with writer(tmp_path) as owner:
        intent, _ = approve(owner, LIVE)
        with (
            pytest.raises(StateError),
            step(owner, decision(owner, 102), intent.op_id),
        ):
            pytest.fail("recovery writes need an audit")
        with step(owner, decision(owner, 102), intent.op_id, audit) as db:
            db.execute(
                "UPDATE operation SET changed_at = 102 WHERE op_id = ?",
                (intent.op_id,),
            )
    assert actions(tmp_path) == ["authorize", "retain"]
