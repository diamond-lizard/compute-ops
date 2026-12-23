#!/usr/bin/env python3
# Imported by the CLI commands which declare where durable state begins.
"""Choose the directory an operator is asked to declare durable; read-only."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem, Mount

_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY


def _mount(path: Path, fs: Filesystem) -> Mount:
    with descriptor(path, _FLAGS) as fd:
        return fs.mount(fd)


def _highest(nearest: Path, fs: Filesystem) -> Path:
    """Climb while each directory can be read and is on the same mount."""
    found, mount = nearest, _mount(nearest, fs)
    for parent in nearest.parents:
        try:
            above = _mount(parent, fs)
        except PermissionError:
            break
        if above != mount:
            break
        found = parent
    return found


def durable_ancestor(root: Path, fs: Filesystem) -> Path:
    """Return the highest readable directory above ``root`` on its mount.

    Publication opens and syncs every directory from the answer down to
    ``root``, so the climb ends below the first one that cannot be read. The
    caller must have the operator declare the answer durable. Nothing is
    changed, and admission still checks the whole path again.

    Raises ``StateError`` when ``root`` is itself a mount point, which leaves
    no directory above it on the same mount, and ``OSError`` when the nearest
    existing directory above ``root`` cannot be read.
    """
    target = root.resolve()
    nearest = next((path for path in target.parents if path.is_dir()), None)
    if nearest is None or (
        target.is_dir() and _mount(target, fs) != _mount(nearest, fs)
    ):
        message = (
            f"The state directory {target} is a mount point; "
            "set state_dir to a directory inside it"
        )
        raise StateError(message)
    return _highest(nearest, fs)
