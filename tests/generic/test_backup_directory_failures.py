#!/usr/bin/env python3
# Check staged backup directory publication with real descriptors and renames.
"""A stage publishes once without replacement and uncertain outcomes keep data."""

import os
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from backup_directory_support import abandon, fill, moving, names, pinned_parent

from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.backup_stage import Outcome
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_parent import Parent

parent = pytest.fixture(pinned_parent)


def test_replaced_stage_is_refused_and_foreign_directory_untouched(
    parent: Parent,
) -> None:
    with staged_directory(parent, "out", native_filesystem()) as stage:
        stage.path.rename(parent.path / "moved")
        stage.path.mkdir()
        (stage.path / "foreign").write_text("x")
        with pytest.raises(StateError, match="changed"):
            stage.publish()
    assert (stage.path / "foreign").read_text() == "x"
    assert (parent.path / "moved").is_dir()
    assert not (parent.path / "out").exists()


def test_post_rename_sync_failure_keeps_output(parent: Parent) -> None:
    def sync(fd: int) -> None:
        if fd == parent.fd:
            raise OSError(5, "boom")
        os.fsync(fd)

    filesystem = replace(native_filesystem(), sync_directory=sync)
    with staged_directory(parent, "out", filesystem) as stage:
        fill(stage.fd)
        with pytest.raises(StateError, match="unconfirmed") as caught:
            stage.publish()
    assert str(parent.path / "out") in str(caught.value)
    assert stage.outcome is Outcome.UNCERTAIN
    assert names(parent) == ["out"]
    assert (parent.path / "out" / "data").read_text() == "payload"


def test_rename_that_moves_then_raises_names_the_published_output(
    parent: Parent,
) -> None:
    filesystem = moving(native_filesystem(), OSError(5, "lost reply"))
    with staged_directory(parent, "out", filesystem) as stage:
        fill(stage.fd)
        with pytest.raises(StateError, match="may exist at") as caught:
            stage.publish()
    assert str(parent.path / "out") in str(caught.value)
    assert "stage kept" not in str(caught.value)
    assert stage.outcome is Outcome.UNCERTAIN
    assert (parent.path / "out" / "data").read_text() == "payload"
    assert names(parent) == ["out"]


def test_failed_body_keeps_filled_stage_private(parent: Parent) -> None:
    with pytest.raises(RuntimeError):
        abandon(parent)
    [kept] = names(parent)
    assert kept.startswith(".backup-stage-")
    assert (parent.path / kept / "data").read_text() == "payload"
    assert (parent.path / kept).stat().st_mode & 0o077 == 0
