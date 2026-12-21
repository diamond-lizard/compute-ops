#!/usr/bin/env python3
# Persist the stable coordination entries of a qualified publication root.
"""Only the exclusive section may sync the writer and guard files."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.layout_entries import GUARD, WRITER
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import private_file, verify_file

if TYPE_CHECKING:
    from compute_ops.core.state.publication_io import Publication


def sync_locks(job: Publication) -> None:
    """Sync both lock files and the root directory on the qualified mount."""
    for name in (WRITER, GUARD):
        private_file(job.root, name)
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        with descriptor(name, flags, directory=job.root) as fd:
            verify_file(job.root, name, fd)
            job.fs.require_mount(fd, job.mount)
            job.fs.sync_file(fd)
    job.fs.sync_directory(job.root)
