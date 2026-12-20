#!/usr/bin/env python3
# Pin the private backups directory below the state root, creating it once.
"""Validate an existing directory before use; sync the root after creating one."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_parent import Parent
from compute_ops.core.state.managed_paths import entry, pin_directory
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from contextlib import ExitStack

    from compute_ops.core.state.filesystem import Filesystem
    from compute_ops.core.state.locks import WriterLock

_NAME = "backups"


def _create(root: int, filesystem: Filesystem) -> None:
    """Make the only managed-root change, without altering existing modes."""
    os.mkdir(_NAME, 0o700, dir_fd=root)
    filesystem.sync_directory(root)


def default_parent(
    stack: ExitStack, owner: WriterLock, filesystem: Filesystem
) -> Parent:
    """Return the validated, pinned `backups` directory of the writer's root."""
    root = owner.require_root(owner.root)
    path = owner.root / _NAME
    try:
        try:
            entry(root, _NAME)
        except FileNotFoundError:
            _create(root, filesystem)
        fd = pin_directory(stack, path, root)
    except OSError as error:
        message = f"Cannot use {path} as a private backups directory"
        raise StateError(message) from error
    return Parent(path, fd)
