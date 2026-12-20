#!/usr/bin/env python3
# Verify safe operation-object retirement before and after archive with make pytest.
"""An idle lock can still belong to an operation with future obligations."""

import fcntl
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from handoff_support import exhausted
from installation_support import install
from operation_support import decision, object_path, start, update
from state_support import ACCOUNT

from compute_ops.core.state.connections import connection
from compute_ops.core.state.history import archive
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import WriterLock, writer
from compute_ops.core.state.operation_retirement import retire
from compute_ops.core.state.operations import resume
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("archive_first", [False, True])
def test_retirement_does_not_depend_on_archive(
    tmp_path: Path,
    *,
    archive_first: bool,
) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        attempt = start(owner)
        with update(owner) as db:
            reject(db, ACCOUNT, attempt.attempt_id, Rejection.REFUSED, 2)
        with pytest.raises(StateError, match="still running"):
            retire(owner, attempt.op_id)
    with writer(tmp_path) as owner:
        terminal = decision(owner, 3)
        if not archive_first:
            assert retire(owner, attempt.op_id)
        with installation(tmp_path, owner) as tree, connection(tree.path, tree) as db:
            archive(db, terminal.expected, attempt.op_id, 4)
        assert retire(owner, attempt.op_id) is archive_first
        assert not object_path(tmp_path, attempt.op_id).exists()
        with pytest.raises(StateError, match="current installation"):
            resume(owner, decision(owner, 5), attempt.op_id)


def test_exhaustion_does_not_retire_linked_cleanup(tmp_path: Path) -> None:
    intent = exhausted(tmp_path)
    with writer(tmp_path) as owner:
        with pytest.raises(StateError, match="possible work"):
            retire(owner, intent.op_id)
        with pytest.raises(StateError, match="unfinished"):
            resume(owner, decision(owner, 9), intent.op_id)
    assert object_path(tmp_path, intent.op_id).is_file()


def _reject_busy(owner: WriterLock, key: str) -> None:
    with pytest.raises(StateError, match="busy"):
        retire(owner, key)


def test_orphan_must_be_canonical_and_idle(tmp_path: Path) -> None:
    install(tmp_path)
    key = uuid4().hex
    path = object_path(tmp_path, key)
    path.touch(mode=0o600)
    with writer(tmp_path) as owner:
        with path.open("rb") as existing:
            fcntl.flock(existing, fcntl.LOCK_SH)
            _reject_busy(owner, key)
        assert path.exists()
        with pytest.raises(StateError, match="identity"):
            retire(owner, "../writer")
        assert retire(owner, key)
        assert not retire(owner, key)
