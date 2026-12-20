#!/usr/bin/env python3
# Check staged backup directory publication with real descriptors and renames.
"""A stage publishes once without replacement and uncertain outcomes keep data."""

import os
from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.backup_parent import Parent
from compute_ops.core.state.filesystem import Filesystem, native_filesystem

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.native_rename import Move


def pinned_parent(tmp_path: Path) -> Iterator[Parent]:
    """Pin an ordinary user directory, deliberately not mode 0700."""
    tmp_path.chmod(0o755)
    fd = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield Parent(tmp_path, fd)
    finally:
        os.close(fd)


def names(parent: Parent) -> list[str]:
    """List parent entries."""
    return sorted(child.name for child in parent.path.iterdir())


def fill(fd: int) -> None:
    """Assemble one file the way a caller owning the stage would."""
    with open("data", "w", opener=lambda n, f: os.open(n, f, 0o600, dir_fd=fd)) as out:
        out.write("payload")


def moving(real: Filesystem, then: Exception | None) -> Filesystem:
    """Perform the real rename, then optionally report a lost reply."""

    def rename(fd: int, old: str, new: str, move: Move) -> None:
        real.rename(fd, old, new, move)
        if then is not None:
            raise then

    return replace(real, rename=rename)


def abandon(parent: Parent) -> None:
    """Fail inside the context after assembling contents."""
    with staged_directory(parent, "out", native_filesystem()) as stage:
        fill(stage.fd)
        raise RuntimeError
