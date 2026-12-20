#!/usr/bin/env python3
# Select Linux renameat2 and identify pinned mounts via the public statx ABI.
"""Device numbers alone cannot detect same-device bind mount crossings."""

import ctypes
import os
import struct
from functools import cache
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.native_rename import Rename, RenameCall, sibling_rename
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable

_RENAME_NOREPLACE: Final = 1
_RENAME_EXCHANGE: Final = 2
_AT_EMPTY_PATH: Final = 0x1000
_STATX_MNT_ID: Final = 0x1000
# linux/stat.h: fixed struct size and byte offset of __u64 stx_mnt_id.
_STATX_SIZE: Final = 0x100
_MOUNT_OFFSET: Final = 0x90


def linux_rename(call: RenameCall) -> Rename:
    """Bind no-replace and populated-directory exchange without emulation."""
    return sibling_rename(call, exclusive=_RENAME_NOREPLACE, exchange=_RENAME_EXCHANGE)


@cache
def _statx() -> Callable[[int, bytes], bytes]:
    """Require kernel mount identity on actual open descriptors."""
    try:
        statx = ctypes.CDLL(None, use_errno=True).statx
    except (AttributeError, OSError) as error:
        message = "Missing statx; cannot verify installation mount identity"
        raise StateError(message) from error
    statx.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_uint,
        ctypes.c_void_p,
    ]
    statx.restype = ctypes.c_int

    def read(fd: int, name: bytes) -> bytes:
        data = ctypes.create_string_buffer(_STATX_SIZE)
        # AT_SYMLINK_NOFOLLOW | AT_NO_AUTOMOUNT for one direct child.
        flags = 0x100 | 0x800 if name else _AT_EMPTY_PATH
        if statx(fd, name, flags, _STATX_MNT_ID, data) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        return data.raw

    return read


def linux_mount_id(fd: int, name: bytes = b"") -> int:
    """Read the live mount ID without opening a SQLite inode."""
    return decode_mount(_statx()(fd, name))


def decode_mount(data: bytes) -> int:
    """Reject unsupported masks and automount triggers, never guess an ID."""
    mask, attributes = struct.unpack_from("=I4xQ", data)
    supported = struct.unpack_from("=Q", data, 0x38)[0]
    if not mask & _STATX_MNT_ID or attributes & supported & 0x1000:
        message = "Missing mount ID or automount trigger in managed state"
        raise StateError(message)
    return int(struct.unpack_from("=Q", data, _MOUNT_OFFSET)[0])
