#!/usr/bin/env python3
# Select Linux renameat2 and identify pinned mounts via the public statx ABI.
"""Device numbers alone cannot detect same-device bind mount crossings."""

import ctypes
import os
import struct
from collections.abc import Callable
from typing import Final

from vast_engine.state.native_rename import Rename, RenameCall, sibling_rename
from vast_engine.state.schema import StateError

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


def linux_mount_id() -> Callable[[int], int]:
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

    def identify(fd: int) -> int:
        data = ctypes.create_string_buffer(_STATX_SIZE)
        if statx(fd, b"", _AT_EMPTY_PATH, _STATX_MNT_ID, data) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        if not struct.unpack_from("=I", data)[0] & _STATX_MNT_ID:
            message = "Kernel did not supply a mount ID; refusing publication"
            raise StateError(message)
        return int(struct.unpack_from("=Q", data, _MOUNT_OFFSET)[0])

    return identify
