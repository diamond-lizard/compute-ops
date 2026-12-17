#!/usr/bin/env python3
# Exercise persistent workspace admission.
"""Persistent selection verifies the override, the workspace and its lifetime."""

from typing import TYPE_CHECKING

import pytest
from storage_probe import Storage
from temp_storage import PERSISTENT_ROOT, ROUTINE_ROOT, choices, workspace

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("kind", ["tmpfs", "unknown", "overlay"])
def test_persistent_override_has_no_silent_fallback(tmp_path: Path, kind: str) -> None:
    candidates = choices({PERSISTENT_ROOT: str(tmp_path)}, persistent=True)
    with (
        pytest.raises(OSError, match=PERSISTENT_ROOT),
        workspace(candidates, persistent=True, inspect=lambda _: Storage(kind)),
    ):
        pytest.fail("accepted unverified persistent storage")


def test_persistent_checks_the_created_workspace_again(tmp_path: Path) -> None:
    def changed(path: Path) -> Storage:
        if path == tmp_path:
            return Storage("xfs", persistent=True)
        return Storage("tmpfs")

    candidates = choices({PERSISTENT_ROOT: str(tmp_path)}, persistent=True)
    with (
        pytest.raises(OSError, match="Storage changed"),
        workspace(candidates, persistent=True, inspect=changed),
    ):
        pytest.fail("unexpected filesystem change accepted")
    assert not list(tmp_path.iterdir())


def test_persistent_parent_is_not_the_disposable_path(tmp_path: Path) -> None:
    env = {PERSISTENT_ROOT: str(tmp_path), ROUTINE_ROOT: "ignored"}
    disk = Storage("xfs", persistent=True)
    roots = choices(env, persistent=True)
    with workspace(roots, persistent=True, inspect=lambda _: disk) as (base, _, reason):
        assert reason == PERSISTENT_ROOT
        assert base.parent.parent == tmp_path
