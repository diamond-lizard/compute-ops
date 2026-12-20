#!/usr/bin/env python3
# Exercise independent liveness observations with make pytest.
"""Readers neither grant execution authority nor silently repair failed probes."""

import fcntl
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

import pytest
from installation_support import install, restore_copy
from observation_support import only
from operation_support import decision, destroy, object_path, start

from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshot_bracket import bracket
from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from pathlib import Path


def test_shared_readers_and_unrelated_writer_are_not_execution(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        key = start(owner).op_id
        assert only(tmp_path).liveness is Liveness.ACTIVE
    path = object_path(tmp_path, key)
    with writer(tmp_path) as other, path.open("rb") as reader:
        fcntl.flock(reader, fcntl.LOCK_SH)
        with ThreadPoolExecutor(2) as pool:
            tasks = [pool.submit(only, tmp_path) for _ in range(2)]
            results = [job.result(timeout=10).liveness for job in tasks]
            assert results == [Liveness.INACTIVE, Liveness.INACTIVE]
        other.require_root(tmp_path)
    with writer(tmp_path) as owner:
        resume(owner, decision(owner, 3), key)
        assert only(tmp_path).liveness is Liveness.ACTIVE


@pytest.mark.parametrize("unsafe", ["missing", "symlink", "public", "directory"])
def test_unknown_probe_never_repairs_the_object(tmp_path: Path, unsafe: str) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        path = object_path(tmp_path, destroy(owner).op_id)
    path.unlink()
    if unsafe == "symlink":
        path.symlink_to(tmp_path / "writer.lock")
    elif unsafe == "public":
        path.touch()
        path.chmod(0o640)
    elif unsafe == "directory":
        path.mkdir(mode=0o700)
    before = list(path.parent.iterdir())
    assert only(tmp_path).liveness is Liveness.UNKNOWN
    with pytest.raises(StateError, match="inspect state locks"):
        bracket(tmp_path, lambda _: pytest.fail("uncertain join"))
    assert list(path.parent.iterdir()) == before


def test_retired_work_never_inherits_a_live_lock(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        key = start(owner).op_id
        previous = decision(owner, 3)
    restore_copy(tmp_path, previous.expected)
    path = object_path(tmp_path, key)
    assert not path.exists()
    path.touch(mode=0o600)
    with path.open("rb") as stale:
        fcntl.flock(stale, fcntl.LOCK_EX)
        facts = observe(tmp_path)
        assert facts.recovery is not None
        (item,) = facts.operations
        assert item.liveness is Liveness.TERMINAL
        assert item.work.outcome.disposition == "retired"
        assert item.work.outcome.origin != facts.observed.installation_id
