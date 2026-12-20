#!/usr/bin/env python3
# Compose the platform primitives used by the private installation publisher.
"""Separate atomic filesystem capability from independent storage qualification."""

import os
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state import darwin_filesystem as darwin
from compute_ops.core.state.linux_filesystem import linux_mount_id, linux_rename
from compute_ops.core.state.native_rename import Move, Rename, system_rename
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.installation_guard import Guard


@dataclass(frozen=True, slots=True)
class Mount:
    """Compare both filesystem device and mount for pinned objects."""

    device: int
    mount_id: int


@dataclass(frozen=True, slots=True)
class Filesystem:
    """Supply all native effects explicitly to each publication attempt."""

    rename: Rename
    identify: Callable[[int], int]
    sync_file: Callable[[int], None]
    sync_directory: Callable[[int], None] = os.fsync

    def mount(self, fd: int) -> Mount:
        """Read identity from the open object, not a cached path lookup."""
        return Mount(os.fstat(fd).st_dev, self.identify(fd))

    def require_mount(self, fd: int, expected: Mount) -> None:
        """Reject an unexpected mount before any operation on its contents."""
        if self.mount(fd) != expected:
            message = "Installation crosses a mount; use one local filesystem"
            raise StateError(message)

    def switch(self, guard: Guard, source: str, target: str, operation: Move) -> None:
        """Sync the pinned parent immediately after the single namespace change."""
        owner = guard.require_exclusive()
        owner.activity.require_idle()
        owner.write_slot.require_idle()
        parent = guard.directory()
        self.rename(parent, source, target, operation)
        self.sync_directory(parent)


def native_filesystem(platform: str = sys.platform) -> Filesystem:
    """Build the adapter on demand, never resolve missing symbols at import."""
    if platform == "linux":
        move = linux_rename(system_rename("renameat2"))
        return Filesystem(move, linux_mount_id, os.fsync)
    if platform == "darwin":
        move = darwin.darwin_rename(system_rename("renameatx_np"))
        return Filesystem(move, darwin.darwin_mount_id, darwin.full_sync)
    message = f"No atomic installation adapter for {platform}"
    raise StateError(message)
