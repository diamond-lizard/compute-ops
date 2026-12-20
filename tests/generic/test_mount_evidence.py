#!/usr/bin/env python3
# Exercise managed child mount checks without creating privileged mounts.
"""Distinguish mount changes from device changes and optional absent files."""

import os
import struct
from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest

from compute_ops.core.state import darwin_filesystem as darwin
from compute_ops.core.state import linux_filesystem as linux
from compute_ops.core.state.managed_paths import pin_directory
from compute_ops.core.state.mount_evidence import require_mount
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "name",
    [
        "active",
        "stage-" + "a" * 32,
        "publication.v1",
        "managed.v1",
        "state.sqlite3",
        "state.sqlite3-wal",
        "state.sqlite3-shm",
        "state.sqlite3-journal",
        "operations",
        "execution.lock",
        "known-hosts",
        "pin",
    ],
)
def test_equal_device_foreign_mount(tmp_path: Path, name: str) -> None:
    def identify(_fd: int, child: bytes) -> int:
        return 2 if child == os.fsencode(name) else 1

    with ExitStack() as stack:
        fd = pin_directory(stack, tmp_path)
        with pytest.raises(StateError, match="crosses a mount"):
            require_mount(fd, name, tmp_path.stat().st_dev, identify=identify)


def test_device_and_pinned_lookup_failures(tmp_path: Path) -> None:
    def unavailable(_fd: int, _child: bytes) -> int:
        raise FileNotFoundError

    with ExitStack() as stack:
        fd = pin_directory(stack, tmp_path)
        device = tmp_path.stat().st_dev
        with pytest.raises(StateError, match="filesystem crossing"):
            require_mount(fd, "active", device + 1)
        with pytest.raises(StateError, match="pinned"):
            require_mount(fd, "active", device, identify=unavailable)
        with pytest.raises(FileNotFoundError):
            require_mount(fd, "state.sqlite3-shm", device)


def test_linux_missing_mask_and_automount() -> None:
    data = bytearray(256)
    with pytest.raises(StateError, match="mount"):
        linux.decode_mount(bytes(data))
    struct.pack_into("=I4xQ", data, 0, 0x1000, 0x1000)
    struct.pack_into("=Q", data, 56, 0x1000)
    with pytest.raises(StateError, match="automount"):
        linux.decode_mount(bytes(data))


def test_darwin_physical_volume_and_mount_status() -> None:
    def directory(status: int, high: int) -> bytes:
        return struct.pack("=10I", 40, 0x80000008, 0, 4, 0, 128, 2, status, 5, high)

    assert darwin.decode_mount(directory(0, 1), child=True) != darwin.decode_mount(
        directory(0, 2), child=True
    )
    for invalid in (directory(1, 1), directory(2, 1), directory(0, 1)[:-1], bytes(40)):
        with pytest.raises(StateError, match="mount"):
            darwin.decode_mount(invalid, child=True)
