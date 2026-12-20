#!/usr/bin/env python3
# Check who may step or finish and what finishing leaves behind.
"""Only the running operation may write or finish; finishing keeps durable work."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from operation_support import busy, decision, start
from state_support import ACCOUNT

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_steps import finish, step
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

OWN_LOCK = "Operation requires its own execution lock"


def test_wrong_operation_cannot_step_or_finish(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        other = "f" * 32
        with pytest.raises(StateError, match=OWN_LOCK):
            finish(owner, other)
        with (
            pytest.raises(StateError, match=OWN_LOCK),
            step(owner, decision(owner, 2), other),
        ):
            pytest.fail("another operation's step must not run")
        assert busy(tmp_path, sent.op_id)


def test_idle_writer_cannot_step_or_finish_again(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        finish(owner, sent.op_id)
        with pytest.raises(StateError, match=OWN_LOCK):
            finish(owner, sent.op_id)
        with (
            pytest.raises(StateError, match=OWN_LOCK),
            step(owner, decision(owner, 2), sent.op_id),
        ):
            pytest.fail("an idle writer must not step")


def test_finish_releases_the_lock_but_not_durable_obligations(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        with step(owner, decision(owner, 2), sent.op_id) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 2)
        before = local_evidence(tmp_path).observed
        finish(owner, sent.op_id)
        assert local_evidence(tmp_path).observed == before
        assert not busy(tmp_path, sent.op_id)
        resume(owner, decision(owner, 3), sent.op_id)
        assert busy(tmp_path, sent.op_id)
