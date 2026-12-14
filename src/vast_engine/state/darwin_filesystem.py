#!/usr/bin/env python3
# Bind Darwin's renameatx_np and full regular-file flush for publication.
"""Reject unsupported storage instead of downgrading a requested barrier."""

import fcntl
import os
from typing import Final

from vast_engine.state.native_rename import Rename, RenameCall, sibling_rename

_RENAME_EXCL: Final = 0x00000004
_RENAME_SWAP: Final = 0x00000002
_F_FULLFSYNC: Final = 51


def darwin_rename(call: RenameCall) -> Rename:
    """Bind the Darwin flags, which differ from Linux for first publication."""
    return sibling_rename(call, exclusive=_RENAME_EXCL, exchange=_RENAME_SWAP)


def darwin_mount_id(fd: int) -> int:
    """Return the Darwin filesystem device of the pinned object."""
    return os.fstat(fd).st_dev


def full_sync(fd: int) -> None:
    """Ask the storage device to flush after syncing a regular file."""
    fcntl.fcntl(fd, _F_FULLFSYNC)
