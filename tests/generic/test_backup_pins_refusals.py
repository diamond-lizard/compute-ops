#!/usr/bin/env python3
# Check unsafe or non-canonical known-hosts entries are refused with make pytest.
"""Unsafe source entries are StateError, never a corrupt-copy mismatch."""

import os
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from backup_pins_faults import crossing
from backup_pins_support import hosts, parent_of, put, take
from installation_support import install
from pin_support import fingerprints

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable

NAMES = [
    "0000000000000000",
    "8000000000000000",
    "ffffffffffffffff",
    "7FFFFFFFFFFFFFFF",
    "000000000000001",
    "00000000000000001",
    "0000000000000002.tmp",
]


@pytest.mark.parametrize("name", NAMES)
def test_noncanonical_names_are_refused(tmp_path: Path, name: str) -> None:
    root = tmp_path / "state"
    install(root)
    put(root, name, b"x")
    with parent_of(tmp_path) as base, pytest.raises(StateError, match="Unexpected"):
        take(root, base, fingerprints)


def _loose(path: Path) -> None:
    path.write_bytes(b"x")
    path.chmod(0o640)


def _link(path: Path) -> None:
    os.link(path.with_name(slot_name(1)), path)


def _symlink(path: Path) -> None:
    path.symlink_to("missing")


@pytest.mark.parametrize(
    ("make", "match"),
    [
        (_symlink, "private state"),
        (os.mkfifo, "private state"),
        (Path.mkdir, "private state"),
        (_loose, "private state"),
        (_link, "multiply linked"),
    ],
)
def test_unsafe_entries_are_unsafe_not_corrupt(
    tmp_path: Path, make: Callable[[Path], object], match: str
) -> None:
    root = tmp_path / "state"
    install(root)
    make(hosts(root) / slot_name(2))
    with parent_of(tmp_path) as base, pytest.raises(StateError, match=match) as raised:
        take(root, base, fingerprints)
    assert not isinstance(raised.value, SnapshotMismatchError)
    assert not (base.path / "backup").exists()


def test_a_staged_directory_on_another_mount_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    fs = crossing(native_filesystem())
    with parent_of(tmp_path) as base, pytest.raises(StateError, match="mount"):
        take(root, base, fingerprints, fs)
