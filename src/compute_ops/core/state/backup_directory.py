#!/usr/bin/env python3
# Create a private sibling stage next to a backup destination and expose it.
"""Discard only the original empty stage; retain anything incomplete or uncertain."""

import os
from contextlib import contextmanager
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_parent import (
    STAGE_PREFIX,
    Parent,
    is_empty,
    require_absent,
    require_component,
    verify_parent,
)
from compute_ops.core.state.backup_stage import Outcome, StagedDirectory
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from compute_ops.core.state.filesystem import Filesystem

_FLAGS: Final = os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY | os.O_DIRECTORY


def _token() -> str:
    return os.urandom(16).hex()


def _discard(staged: StagedDirectory) -> None:
    """Remove the verified, still-empty stage; otherwise it stays, private."""
    if staged.outcome is not Outcome.OPEN:
        return
    try:
        staged.verify()
        if is_empty(staged.fd):
            os.rmdir(staged.name, dir_fd=staged.parent.fd)
    except OSError, StateError:
        return


def _require_fresh(staged: StagedDirectory, info: os.stat_result) -> None:
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        message = f"Backup stage is not private: {staged.path}"
        raise StateError(message)
    if not is_empty(staged.fd):
        message = f"Backup stage is not fresh: {staged.path}"
        raise StateError(message)


@contextmanager
def staged_directory(
    parent: Parent,
    final: str,
    filesystem: Filesystem,
    token: Callable[[], str] = _token,
) -> Iterator[StagedDirectory]:
    """Create `.backup-stage-<token>` beside `final` and keep it pinned while open."""
    require_component(final)
    verify_parent(parent)
    mount = filesystem.mount(parent.fd)
    require_absent(parent.fd, final)
    name = STAGE_PREFIX + token()
    require_component(name.removeprefix(STAGE_PREFIX))
    os.mkdir(name, mode=0o700, dir_fd=parent.fd)
    with descriptor(name, _FLAGS, directory=parent.fd) as fd:
        info = os.fstat(fd)
        identity = (info.st_dev, info.st_ino)
        path = parent.path / name
        staged = StagedDirectory(
            path, fd, name, parent, final, mount, identity, filesystem
        )
        try:
            _require_fresh(staged, info)
            staged.verify()
            yield staged
        finally:
            _discard(staged)
