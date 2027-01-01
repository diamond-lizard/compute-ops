#!/usr/bin/env python3
# Verify which operation lock files are removed, on real state, with make pytest.
"""An idle lock can still belong to an operation with future obligations."""

import fcntl
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from handoff_support import exhausted
from installation_support import install
from operation_support import decision, destroy, object_path, refuse, start, update
from state_support import ACCOUNT

from compute_ops.core.state.attempts import mark_unclear
from compute_ops.core.state.cleanup_end import end_cleanup
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_sweep import sweep
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_only_the_next_begin_removes_a_finished_jobs_file(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        done = object_path(tmp_path, refuse(owner))
    assert done.is_file()
    with writer(tmp_path) as owner:
        new = destroy(owner)
        assert not done.exists()
        assert object_path(tmp_path, new.op_id).is_file()


def test_exhaustion_does_not_retire_linked_cleanup(tmp_path: Path) -> None:
    intent = exhausted(tmp_path)
    with writer(tmp_path) as owner:
        with pytest.raises(StateError, match="unfinished"):
            resume(owner, decision(owner, 9), intent.op_id)
        destroy(owner)
    assert object_path(tmp_path, intent.op_id).is_file()


def test_a_failed_rental_with_an_unclear_attempt_keeps_its_file(
    tmp_path: Path,
) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        sent = start(owner)
        with update(owner) as db:
            mark_unclear(db, ACCOUNT, sent.attempt_id, 2)
            assert end_cleanup(db, sent.op_id, 3)
    warned: list[str] = []
    with writer(tmp_path) as owner:
        sweep(owner, warn=warned.append)
        assert warned == []
        resume(owner, decision(owner, 4), sent.op_id)
    assert object_path(tmp_path, sent.op_id).is_file()


def test_a_pending_deletion_keeps_its_file(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        intent = destroy(owner)
    warned: list[str] = []
    with writer(tmp_path) as owner:
        sweep(owner, warn=warned.append)
        assert warned == []
        resume(owner, decision(owner, 11), intent.op_id)
    assert object_path(tmp_path, intent.op_id).is_file()


def test_only_an_idle_object_of_a_recorded_job_is_removed(tmp_path: Path) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        key = refuse(owner)
    path = object_path(tmp_path, key)
    unrecorded = object_path(tmp_path, uuid4().hex)
    others = (unrecorded, path.with_name("notes.lock"), path.with_name(key))
    for other in others:
        other.touch(mode=0o600)
    warned: list[str] = []
    with writer(tmp_path) as owner:
        with path.open("rb") as existing:
            fcntl.flock(existing, fcntl.LOCK_SH)
            sweep(owner, warn=warned.append)
        assert path.exists()
        busy = f"{path.name} (Operation lock is busy: {path.name})"
        assert warned == [f"Could not remove old operation lock files: {busy}"]
        sweep(owner, warn=warned.append)
    assert not path.exists()
    assert len(warned) == 1
    assert all(other.exists() for other in others)
