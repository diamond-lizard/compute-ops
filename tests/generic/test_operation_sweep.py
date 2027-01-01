#!/usr/bin/env python3
# Check what a begin says about old lock files it cannot remove, with make pytest.
"""Real entries in the real operations directory; the begin itself succeeds."""

import fcntl
import os
from contextlib import contextmanager
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from operation_support import destroy, object_path, refuse

from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_sweep import sweep

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

_UNSAFE = "Expected a private state directory or file owned by this user"


@contextmanager
def _stuck(path: Path, how: str) -> Iterator[str]:
    """Put an unremovable entry at the path and give the reason it should get."""
    if how == "symlink":
        path.symlink_to(path.parents[2] / "writer.lock")
    elif how == "directory":
        path.mkdir(mode=0o700)
    else:
        path.touch(mode=0o600)
    if how == "public":
        path.chmod(0o640)
    if how != "busy":
        yield _UNSAFE
        return
    with path.open("rb") as held:
        fcntl.flock(held, fcntl.LOCK_SH)
        yield f"Operation lock is busy: {path.name}"


@pytest.mark.parametrize("how", ["busy", "symlink", "directory", "public"])
def test_a_file_which_stays_is_named_once_and_stops_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], how: str
) -> None:
    install(tmp_path)
    with writer(tmp_path) as owner:
        first = object_path(tmp_path, refuse(owner))
    with writer(tmp_path) as owner:
        second = object_path(tmp_path, refuse(owner))
    with _stuck(first, how) as reason, writer(tmp_path) as owner:
        capsys.readouterr()
        new = destroy(owner)
        said = capsys.readouterr().err
    left = f"{first.name} ({reason})"
    assert said == f"Could not remove old operation lock files: {left}\n"
    assert os.path.lexists(first)
    assert not second.exists()
    assert object_path(tmp_path, new.op_id).is_file()


def test_a_sweep_which_cannot_look_warns_once_and_returns(tmp_path: Path) -> None:
    warned: list[str] = []
    with writer(tmp_path, create=True) as owner:
        sweep(owner, warn=warned.append)
    (line,) = warned
    start = "Could not check for old operation lock files: Cannot guard "
    assert line.startswith(start)
