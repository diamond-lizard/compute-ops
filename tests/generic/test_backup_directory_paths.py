#!/usr/bin/env python3
# Check staged backup directory publication with real descriptors and renames.
"""A stage publishes once without replacement and uncertain outcomes keep data."""

from typing import TYPE_CHECKING

import pytest
from backup_directory_support import names, pinned_parent

from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_parent import Parent

parent = pytest.fixture(pinned_parent)


@pytest.mark.parametrize(
    "name", ["", ".", "..", "a/b", "a\x00b", ".backup-stage-x", ".BACKUP-Stage-x"]
)
def test_unsafe_final_names_are_refused_without_effects(
    parent: Parent, name: str
) -> None:
    with (
        pytest.raises(StateError),
        staged_directory(parent, name, native_filesystem()),
    ):
        pytest.fail("body must not run")
    assert names(parent) == []


def test_unpublished_empty_stage_is_removed(parent: Parent) -> None:
    with staged_directory(parent, "out", native_filesystem()):
        pass
    assert names(parent) == []


def test_stage_name_collision_is_not_adopted(parent: Parent) -> None:
    (parent.path / ".backup-stage-fixed").mkdir()
    with (
        pytest.raises(FileExistsError),
        staged_directory(parent, "out", native_filesystem(), lambda: "fixed"),
    ):
        pytest.fail("body must not run")
    assert names(parent) == [".backup-stage-fixed"]
