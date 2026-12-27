#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_setup_state_refusals.py
"""The state directory line fails with the reason a command would give."""

import errno
import os
from typing import TYPE_CHECKING

import pytest
from cli_setup_state_damage import (
    damaged,
    interrupted,
    lost,
    nul,
    older,
    pending,
    surrogate,
    torn,
)
from cli_setup_state_support import checked, unwritable, written

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

NOT_PRIVATE = "Expected a private state directory or file owned by this user"


def cannot_use(path: Path, code: int) -> str:
    return (
        f"Cannot use state directory {path}: {os.strerror(code)}; "
        "check its links and that the disk is mounted"
    )


def dangling(top: Path) -> tuple[str, str]:
    (top / "state").symlink_to(top / "gone")
    return str(top / "state"), cannot_use(top / "state", errno.ENOENT)


def looping(top: Path) -> tuple[str, str]:
    (top / "state").symlink_to(top / "state")
    return str(top / "state"), cannot_use(top / "state", errno.ELOOP)


def traversing(top: Path) -> tuple[str, str]:
    path = top / "a" / ".." / "state"
    return str(path), f"Refusing path traversal in state directory {path}"


def a_file(top: Path) -> tuple[str, str]:
    (top / "state").write_text("kept")
    return str(top / "state"), f"State directory {top / 'state'} is not a directory"


def shared(top: Path) -> tuple[str, str]:
    root = top / "state"
    root.mkdir()
    root.chmod(0o755)
    return str(root), f"{root}: {NOT_PRIVATE}"


REFUSED = [dangling, looping, traversing, a_file, shared]
REFUSED += [lost, interrupted, damaged, torn, older, pending, nul, surrogate]


@pytest.mark.parametrize("arrange", REFUSED, ids=lambda case: case.__name__)
def test_unusable_state_fails_with_the_reason(
    tmp_path: Path, arrange: Callable[[Path], tuple[str, str]]
) -> None:
    state_dir, reason = arrange(tmp_path)
    done, line = checked(written(tmp_path, state_dir))
    assert (done.exit_code, done.stderr) == (1, "")
    assert line == f"failed: state directory: {reason}"
    providers = done.stdout.splitlines()[3:]
    assert len(done.stdout.splitlines()) == 7
    assert [text.split(":")[0] for text in providers[1:]] == ["ok", "ok", "ok"]


@pytest.mark.parametrize("made", [False, True], ids=["parent", "empty-root"])
def test_an_area_which_cannot_be_written_fails(tmp_path: Path, *, made: bool) -> None:
    parent = tmp_path / "parent"
    parent.mkdir()
    root = parent / "state"
    if made:
        root.mkdir(mode=0o700)
    closed = root if made else parent
    config = written(tmp_path, str(root))
    with unwritable(closed):
        done, line = checked(config)
    assert done.exit_code == 1
    assert line == (
        f"failed: state directory: {root}: no records found there, and you cannot "
        f"create entries in {closed}"
    )
    assert list(closed.iterdir()) == []
