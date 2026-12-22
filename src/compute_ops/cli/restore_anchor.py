#!/usr/bin/env python3
# Imported by compute_ops.cli.restore_run to name the directory consent declares.
"""A mount point exists independently of anything created for the state."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.lock_descriptors import descriptor

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem, Mount

_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY


def _mount(path: Path, fs: Filesystem) -> Mount:
    with descriptor(path, _FLAGS) as fd:
        return fs.mount(fd)


def mount_point(root: Path, fs: Filesystem) -> Path:
    """Return the topmost directory above ``root`` on the same mount.

    Read-only. Admission still refuses a root that crosses a mount below it.
    """
    target = root.resolve()
    found = next((path for path in target.parents if path.is_dir()), target)
    mount = _mount(found, fs)
    for parent in found.parents:
        if _mount(parent, fs) != mount:
            break
        found = parent
    return found
