#!/usr/bin/env python3
# Bind Darwin's renameatx_np and full regular-file flush for publication.
"""Reject unsupported storage instead of downgrading a requested barrier."""

import ctypes
import fcntl
import os
import struct
from functools import cache
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.native_rename import Rename, RenameCall, sibling_rename
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable

_RENAME_EXCL: Final = 0x00000004
_RENAME_SWAP: Final = 0x00000002
_F_FULLFSYNC: Final = 51


def darwin_rename(call: RenameCall) -> Rename:
    """Bind the Darwin flags, which differ from Linux for first publication."""
    return sibling_rename(call, exclusive=_RENAME_EXCL, exchange=_RENAME_SWAP)


_COMMON: Final = 0x80000008  # RETURNED_ATTRS and OBJTYPE
_REAL_FSID: Final = 0x80
_MOUNT_STATUS: Final = 0x4
_DIRECTORY: Final = 2
_REGULAR: Final = 1
_FILE_SIZE: Final = struct.calcsize("=7IQ")
_DIRECTORY_SIZE: Final = struct.calcsize("=8IQ")


@cache
def _attributes(*, named: bool) -> Callable[[int, bytes], bytes]:
    """Bind the public Darwin metadata calls only on demand."""
    lib = ctypes.CDLL(None, use_errno=True)
    try:
        call = lib.getattrlistat if named else lib.fgetattrlist
    except AttributeError as error:
        message = "Darwin mount metadata unavailable"
        raise StateError(message) from error
    ptr = ctypes.c_void_p
    size = ctypes.c_size_t
    options = ctypes.c_ulong
    if named:
        call.argtypes = [ctypes.c_int, ctypes.c_char_p, ptr, ptr, size, options]
    else:
        call.argtypes = [ctypes.c_int, ptr, ptr, size, options]
    call.restype = ctypes.c_int
    request = struct.pack("=HH5I", 5, 0, _COMMON, 0, _MOUNT_STATUS, 0, _REAL_FSID)

    def read(fd: int, name: bytes) -> bytes:
        result = ctypes.create_string_buffer(_DIRECTORY_SIZE)
        args = (fd, name) if named else (fd,)
        # FSOPT_ATTR_CMN_EXTENDED and FSOPT_NOFOLLOW for the named case.
        if call(*args, request, result, len(result), 0x21 if named else 0x20):
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        return result.raw

    return read


def darwin_mount_id(fd: int, name: bytes = b"") -> int:
    """Require the physical FSID, not the logical device of a volume group."""
    read = _attributes(named=bool(name))
    return decode_mount(read(fd, name), child=bool(name))


def decode_mount(data: bytes, *, child: bool) -> int:
    """Check returned attributes before trusting packed directory and FSID data."""
    if len(data) < _FILE_SIZE:
        message = "Truncated Darwin mount evidence"
        raise StateError(message)
    size, common, volume, directory, file, ext, kind = struct.unpack_from("=7I", data)
    status = _MOUNT_STATUS if kind == _DIRECTORY else 0
    expected = _DIRECTORY_SIZE if status else _FILE_SIZE
    if (
        (common, volume, directory, file, ext) != (_COMMON, 0, status, 0, _REAL_FSID)
        or kind not in (_DIRECTORY, _REGULAR)
        or size != expected
        or size > len(data)
        or (child and status and struct.unpack_from("=I", data, 28)[0])
    ):
        message = "Unsupported Darwin mount evidence or mounted state child"
        raise StateError(message)
    return int(struct.unpack_from("=Q", data, expected - 8)[0])


def full_sync(fd: int) -> None:
    """Ask the storage device to flush after syncing a regular file."""
    fcntl.fcntl(fd, _F_FULLFSYNC)
