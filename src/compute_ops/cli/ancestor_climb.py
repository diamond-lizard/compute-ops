#!/usr/bin/env python3
# Imported by compute_ops.cli.durable_ancestor to walk towards the namespace root.
"""Climb one mount from a directory and record why the climb ended; read-only."""

import os
from enum import Enum, auto
from typing import TYPE_CHECKING

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import directory_identity

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem, Mount

_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY


class ClimbStop(Enum):
    """Why the climb ended where it did."""

    MOUNT_EDGE = auto()
    NAMESPACE_ROOT = auto()
    UNREADABLE = auto()
    DEVICE_CHANGE = auto()


def observe(path: Path, fs: Filesystem) -> tuple[Mount, tuple[int, int]]:
    """Return the mount and the device and inode from one opening of ``path``.

    Raises ``OSError`` if it cannot be read.
    """
    with descriptor(path, _FLAGS) as fd:
        return fs.mount(fd), directory_identity(fd)


def climb(
    nearest: Path, fs: Filesystem
) -> tuple[Path, ClimbStop, Mount, tuple[int, int]]:
    """Climb from ``nearest`` while each directory is readable and on its mount.

    Return the last directory reached, why its parent was not taken, the mount
    of the climb and that directory's device and inode. Only a different mount
    ID is a verified mount edge; a device change under the same ID is not one.
    """
    found = nearest
    mount, identity = observe(nearest, fs)
    for parent in nearest.parents:
        try:
            above, seen = observe(parent, fs)
        except PermissionError:
            return found, ClimbStop.UNREADABLE, mount, identity
        if above.mount_id != mount.mount_id:
            return found, ClimbStop.MOUNT_EDGE, mount, identity
        if above != mount:
            return found, ClimbStop.DEVICE_CHANGE, mount, identity
        found, identity = parent, seen
    return found, ClimbStop.NAMESPACE_ROOT, mount, identity
