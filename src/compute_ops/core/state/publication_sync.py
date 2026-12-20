#!/usr/bin/env python3
# Finish SQLite and filesystem barriers for an exclusively owned private stage.
"""Only a never-live, isolated, closed SQLite file can be opened for fsync."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import MARKER, STAGE
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import private_file, verify_file
from compute_ops.core.state.publication_tree import CHILDREN, Tree
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.installation import Installation


def checkpoint(stage: Installation) -> None:
    """Drain all committed frames and require a complete staged checkpoint."""
    if stage.installation_id is not None:
        message = "Cannot seal an active database"
        raise StateError(message)
    with connection(stage.path, stage) as db:
        result = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if result != (0, 0, 0):
            message = "Staging checkpoint incomplete; inspect open handles"
            raise StateError(message)


def _sync_file(tree: Tree, name: str) -> None:
    private_file(tree.fd, name)
    flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
    with descriptor(name, flags, directory=tree.fd) as fd:
        verify_file(tree.fd, name, fd)
        tree.job.fs.require_mount(fd, tree.job.mount)
        tree.job.fs.sync_file(fd)


def sync_stage(tree: Tree) -> None:
    """Flush copied pins and the closed stage, then its directories bottom-up."""
    if not tree.path.name.startswith(STAGE):
        message = "Only a private staging directory can be sealed"
        raise StateError(message)
    files = tree.files()
    wal = files.get(DATABASE + "-wal")
    if wal is not None and wal.st_size:
        message = "Unexpected WAL frames after staging checkpoint"
        raise StateError(message)
    for name in (DATABASE, MARKER):
        _sync_file(tree, name)
    with ExitStack() as stack:
        for name in CHILDREN:
            _sync_child(tree.child(stack, name))
    tree.job.fs.sync_directory(tree.fd)
    tree.job.fs.sync_directory(tree.job.root)


def _sync_child(child: Tree) -> None:
    for name in child.files():
        _sync_file(child, name)
    child.job.fs.sync_directory(child.fd)
