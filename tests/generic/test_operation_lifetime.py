#!/usr/bin/env python3
# Exercise operation publication and recovery ownership with make pytest.
"""A durable identity links interrupted executions without granting replay."""

from pathlib import Path
from uuid import uuid4

import pytest
from deletion_support import LIVE
from installation_support import install
from operation_support import busy, decision, destroy, object_path, start, update
from state_support import ACCOUNT

from vast_engine.state import operation_ids
from vast_engine.state.attempts import mark_unclear
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.installation_guard import installation_guard
from vast_engine.state.locks import writer
from vast_engine.state.operation_handoff import debit
from vast_engine.state.operations import resume
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence


def test_unresolved_release_and_resume_share_the_same_inode(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        path = object_path(tmp_path, sent.op_id)
        inode = path.stat().st_ino
        assert busy(tmp_path, sent.op_id)
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 2)
        with (
            pytest.raises(StateError, match="still running"),
            installation_guard(tmp_path, exclusive=owner),
        ):
            pytest.fail("switch during a live rental")
    assert not busy(tmp_path, sent.op_id)
    with writer(tmp_path) as owner:
        before = decision(owner, 3)
        resume(owner, before, sent.op_id)
        assert path.stat().st_ino == inode
        assert busy(tmp_path, sent.op_id)
        assert local_evidence(tmp_path).observed == before.expected
        with pytest.raises(StateError, match="still running"):
            destroy(owner)


def test_missing_lock_or_different_installation_cannot_resume(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        intent = destroy(owner)
        before = decision(owner, 11)
    path = object_path(tmp_path, intent.op_id)
    path.unlink()
    with writer(tmp_path) as owner:
        with pytest.raises(StateError, match="Cannot secure"):
            resume(owner, before, intent.op_id)
        with pytest.raises(StateError, match="execution lock"):
            debit(owner, before, intent, LIVE)
    assert not path.exists()
    install(tmp_path)
    with writer(tmp_path) as owner:
        with pytest.raises(StateError, match="Stale"):
            resume(owner, before, intent.op_id)
        with pytest.raises(StateError, match="current installation"):
            resume(owner, decision(owner, 12), intent.op_id)


@pytest.mark.parametrize("existing", [False, True])
def test_collision_never_publishes_half_an_operation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    existing: bool,
) -> None:
    first = install(tmp_path)
    candidate = uuid4()
    path = object_path(tmp_path, candidate.hex)
    if existing:
        path.touch(mode=0o600)
    monkeypatch.setattr(operation_ids, "uuid4", lambda: candidate)
    reason = "Cannot secure" if existing else "collision"
    with writer(tmp_path) as owner, pytest.raises(StateError, match=reason):
        start(owner)
    assert not busy(tmp_path, candidate.hex)
    assert local_evidence(tmp_path).observed == first
    with installation(tmp_path) as tree, snapshot(tree.path) as db:
        assert db.execute("SELECT count(*) FROM operation").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (0,)
