#!/usr/bin/env python3
# Check native sibling scope and actual rename semantics with make pytest.
"""An absent destination and a populated pair require different atomic operations."""

import ctypes
import errno
import os
import re
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.state.darwin_filesystem import darwin_rename
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.linux_filesystem import linux_rename
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.native_rename import Move, Rename, RenameCall, system_rename
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@pytest.mark.parametrize(
    ("adapter", "exclusive"),
    [(linux_rename, 1), (darwin_rename, 4)],
)
def test_native_flags_and_errno_propagation(
    adapter: Callable[[RenameCall], Rename],
    exclusive: int,
) -> None:
    calls: list[tuple[int, bytes, int, bytes, int]] = []

    def unavailable(fd: int, old: bytes, parent: int, new: bytes, flag: int) -> int:
        calls.append((fd, old, parent, new, flag))
        ctypes.set_errno(errno.ENOTSUP)
        return -1

    rename = adapter(unavailable)
    previous = ctypes.get_errno()
    try:
        for operation in Move:
            _unsupported(rename, operation)
    finally:
        ctypes.set_errno(previous)
    assert calls == [(7, b"old", 7, b"new", flag) for flag in (exclusive, 2)]


def _unsupported(rename: Rename, operation: Move) -> None:
    message = re.escape(os.strerror(errno.ENOTSUP))
    with pytest.raises(OSError, match=message) as failure:
        rename(7, "old", "new", operation)
    assert failure.value.errno == errno.ENOTSUP


@pytest.mark.parametrize("name", ["", ".", "..", "a/b", "/a", "x\x00y", "ACTIVE"])
def test_invalid_siblings_never_reach_the_kernel(name: str) -> None:
    rename = native_filesystem().rename
    with pytest.raises(StateError, match="sibling"):
        rename(-1, name, "active", Move.EXCLUSIVE)
    with pytest.raises(StateError, match="sibling"):
        rename(-1, "active", name, Move.EXCHANGE)


def test_unavailable_symbol_and_unsupported_platform_refuse() -> None:
    with pytest.raises(StateError, match="Missing"):
        system_rename("compute_ops_absent_symbol")
    with pytest.raises(StateError, match="No atomic"):
        native_filesystem("unsupported")


def test_real_directory_operations_follow_the_pinned_parent(tmp_path: Path) -> None:
    root = tmp_path / "parent"
    root.mkdir()
    first = root / "first"
    first.mkdir()
    (first / "original").write_bytes(b"one")
    second = root / "second"
    second.mkdir()
    original = first.stat(), second.stat()
    fs = native_filesystem()
    with descriptor(root, os.O_RDONLY | os.O_DIRECTORY) as parent:
        moved = root.rename(tmp_path / "moved")
        root.mkdir()
        with pytest.raises(FileExistsError):
            fs.rename(parent, "first", "second", Move.EXCLUSIVE)
        assert not list((moved / "second").iterdir())
        (moved / "second" / "other").write_bytes(b"two")
        fs.rename(parent, "first", "published", Move.EXCLUSIVE)
        assert not (moved / "first").exists()
        fs.rename(parent, "published", "second", Move.EXCHANGE)
    assert not list(root.iterdir())
    assert os.path.samestat(original[0], (moved / "second").stat())
    assert os.path.samestat(original[1], (moved / "published").stat())
    assert (moved / "second" / "original").read_bytes() == b"one"
    assert (moved / "published" / "other").read_bytes() == b"two"
