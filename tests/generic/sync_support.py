#!/usr/bin/env python3
# Count or fail directory syncs of one chosen directory while syncing all others.
"""A real fsync injected through the writer, never a patched module attribute."""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(slots=True)
class DirectorySync:
    """Sync every directory for real; observe or break only the chosen inode."""

    inode: int
    fail: bool = False
    seen: int = 0

    def __call__(self, fd: int) -> None:
        """Record a sync of the chosen directory, failing it on request."""
        chosen = os.fstat(fd).st_ino == self.inode
        self.seen += chosen
        if chosen and self.fail:
            raise OSError(5, "injected directory sync failure")
        os.fsync(fd)


def syncing(directory: Path, *, fail: bool = False) -> DirectorySync:
    """Prepare a sync callable for the writer's sync_directory parameter."""
    return DirectorySync(directory.stat().st_ino, fail)
