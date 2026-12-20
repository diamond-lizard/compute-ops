#!/usr/bin/env python3
# Check that staging grants follow this writer's own reservation with make pytest.
"""A leftover or substituted stage is preserved for inspection, never granted."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_hold_support import tree
from publication_process import kill_writer

from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout_entries import STAGE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.publication_stage import Stage
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def _found(path: Path, token: str | None = None) -> Stage:
    info = path.stat()
    name = path.name.removeprefix(STAGE) if token is None else token
    return Stage(name, (info.st_dev, info.st_ino), Destination(None, None, None))


@pytest.mark.parametrize("token", ["active", "../active", "", "0" * 32])
def test_unreserved_tokens_are_refused(tmp_path: Path, token: str) -> None:
    install(tmp_path)
    before = tree(tmp_path)
    with (
        writer(tmp_path) as owner,
        installation_guard(tmp_path, exclusive=owner) as guard,
        pytest.raises(StateError, match="not reserved"),
        guarded_installation(guard, owner, stage=_found(tmp_path / "active", token)),
    ):
        pytest.fail("granted an unreserved staging directory")
    assert tree(tmp_path) == before


def test_only_this_writers_reservation_is_granted(tmp_path: Path) -> None:
    root = tmp_path / "state"
    kill_writer(root, "reserved", None)
    (leftover,) = root.glob(f"{STAGE}*")
    stage = _found(leftover)
    before = tree(root)
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        with (
            pytest.raises(StateError, match="not reserved"),
            guarded_installation(guard, owner, stage=stage),
        ):
            pytest.fail("granted a leftover from a killed reservation")
        assert tree(root) == before
        owner.activity.reserve_stage(stage.token, stage.inode)
        with guarded_installation(guard, owner, stage=stage) as grant:
            assert grant.path.parent.name == leftover.name
    assert tree(root) == before


def test_substituted_stage_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "state"
    kill_writer(root, "reserved", None)
    (leftover,) = root.glob(f"{STAGE}*")
    stage = _found(leftover)
    leftover.rename(tmp_path / "original")
    leftover.mkdir(mode=0o700)
    before = tree(root)
    with writer(root) as owner, installation_guard(root, exclusive=owner) as guard:
        owner.activity.reserve_stage(stage.token, stage.inode)
        with (
            pytest.raises(StateError, match="changed since its reservation"),
            guarded_installation(guard, owner, stage=stage),
        ):
            pytest.fail("granted a substituted staging directory")
    assert tree(root) == before
