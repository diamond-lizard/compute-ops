#!/usr/bin/env python3
# Check staged backup directory publication with real descriptors and renames.
"""A stage publishes once without replacement and uncertain outcomes keep data."""

import os
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from backup_directory_support import fill, names, pinned_parent

from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.backup_stage import Outcome
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_parent import Parent

parent = pytest.fixture(pinned_parent)


def test_publish_syncs_stage_then_renames_then_syncs_parent(parent: Parent) -> None:
    calls: list[object] = []
    real = native_filesystem()

    def rename(fd: int, old: str, new: str, move: Move) -> None:
        calls.append(("rename", move))
        real.rename(fd, old, new, move)

    def sync(fd: int) -> None:
        calls.append("parent" if fd == parent.fd else "stage")
        os.fsync(fd)

    filesystem = replace(real, rename=rename, sync_directory=sync)
    with staged_directory(parent, "out", filesystem) as stage:
        assert stage.path.parent == parent.path
        assert os.fstat(stage.fd).st_mode & 0o777 == 0o700
        fill(stage.fd)
        result = stage.publish()
    assert result == parent.path / "out"
    assert stage.outcome is Outcome.PUBLISHED
    assert calls == ["stage", ("rename", Move.EXCLUSIVE), "parent"]
    assert names(parent) == ["out"]
    assert (result / "data").read_text() == "payload"


def test_existing_target_is_refused_before_any_stage(parent: Parent) -> None:
    (parent.path / "out").mkdir()
    with (
        pytest.raises(StateError, match="already exists"),
        staged_directory(parent, "out", native_filesystem()),
    ):
        pytest.fail("body must not run")
    assert names(parent) == ["out"]


def test_late_target_is_kept_and_empty_stage_discarded(parent: Parent) -> None:
    with staged_directory(parent, "out", native_filesystem()) as stage:
        (parent.path / "out").mkdir()
        (parent.path / "out" / "theirs").write_text("keep")
        with pytest.raises(StateError, match="already exists"):
            stage.publish()
    assert names(parent) == ["out"]
    assert (parent.path / "out" / "theirs").read_text() == "keep"


def test_rename_losing_a_race_never_replaces_and_keeps_filled_stage(
    parent: Parent,
) -> None:
    real = native_filesystem()

    def rename(fd: int, old: str, new: str, move: Move) -> None:
        (parent.path / new).mkdir()
        real.rename(fd, old, new, move)

    with staged_directory(parent, "out", replace(real, rename=rename)) as stage:
        fill(stage.fd)
        with pytest.raises(StateError, match="stage kept"):
            stage.publish()
    assert stage.outcome is Outcome.OPEN
    assert names(parent) == [stage.name, "out"]
    assert list((parent.path / "out").iterdir()) == []
    assert (parent.path / stage.name / "data").read_text() == "payload"


def test_publish_is_single_shot(parent: Parent) -> None:
    with staged_directory(parent, "out", native_filesystem()) as stage:
        stage.publish()
        with pytest.raises(StateError, match="already published"):
            stage.publish()
    assert names(parent) == ["out"]
