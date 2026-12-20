#!/usr/bin/env python3
# Bind atomic sibling operations to documented libc interfaces at runtime.
"""Each move is a single syscall on the same pinned directory, never a fallback."""

import ctypes
import os
from collections.abc import Callable
from enum import Enum, auto

from compute_ops.core.state.schema import StateError


class Move(Enum):
    """Never overwrite a destination unless both entries are exchanged."""

    EXCLUSIVE = auto()
    EXCHANGE = auto()


type Rename = Callable[[int, str, str, Move], None]
type RenameCall = Callable[[int, bytes, int, bytes, int], int]


def system_rename(symbol: str) -> RenameCall:
    """Resolve the platform function with thread-local errno capture."""
    try:
        call = ctypes.CDLL(None, use_errno=True)[symbol]
    except (AttributeError, OSError) as error:
        message = f"Missing {symbol}; atomic installation unavailable"
        raise StateError(message) from error
    call.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    call.restype = ctypes.c_int

    def invoke(parent: int, old: bytes, directory: int, new: bytes, flag: int) -> int:
        return int(call(parent, old, directory, new, flag))

    return invoke


def _component(name: str) -> bytes:
    encoded = os.fsencode(name)
    if encoded in (b"", b".", b"..") or b"/" in encoded or b"\x00" in encoded:
        message = "Expected one sibling name for atomic publication"
        raise StateError(message)
    return encoded


def sibling_rename(call: RenameCall, *, exclusive: int, exchange: int) -> Rename:
    """Select exactly one flag and propagate even ambiguous native failures."""
    flags = {Move.EXCLUSIVE: exclusive, Move.EXCHANGE: exchange}

    def move(parent: int, source: str, target: str, operation: Move) -> None:
        if source.casefold() == target.casefold():
            message = "Atomic publication requires distinct sibling names"
            raise StateError(message)
        old, new = _component(source), _component(target)
        if call(parent, old, parent, new, flags[operation]) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), source)

    return move
