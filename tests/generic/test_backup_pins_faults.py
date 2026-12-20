#!/usr/bin/env python3
# Check corrupt copies and changing sources are told apart with make pytest.
"""A bad copy is a mismatch; a moving source or reused stage is plain StateError."""

import os
from typing import TYPE_CHECKING

import pytest
from backup_pins_faults import tampering
from backup_pins_support import guarded, parent_of, put, take
from installation_support import install
from pin_support import fingerprints

from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.backup_pins import copy_pins
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def _flip(fd: int) -> None:
    os.pwrite(fd, b"X", 0)


def _truncate(fd: int) -> None:
    os.ftruncate(fd, 0)


@pytest.mark.parametrize("damage", [_flip, _truncate])
def test_a_corrupt_copy_is_a_mismatch(
    tmp_path: Path, damage: Callable[[int], None]
) -> None:
    root = tmp_path / "state"
    install(root)
    fs = tampering(native_filesystem(), damage)
    with parent_of(tmp_path) as base, pytest.raises(SnapshotMismatchError):
        take(root, base, fingerprints, fs)


def test_an_extra_staged_file_is_a_mismatch(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    with parent_of(tmp_path) as base:

        def extra(_: int) -> None:
            (next(base.path.glob(".backup-stage-*")) / "known-hosts" / "x").touch()

        fs = tampering(native_filesystem(), extra)
        with pytest.raises(SnapshotMismatchError):
            take(root, base, fingerprints, fs)


def test_a_source_changing_while_copied_is_not_a_mismatch(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)

    def change(_: int) -> None:
        put(root, slot_name(1), b"new")

    fs = tampering(native_filesystem(), change)
    with (
        parent_of(tmp_path) as base,
        pytest.raises(StateError, match="changed during") as raised,
    ):
        take(root, base, fingerprints, fs)
    assert not isinstance(raised.value, SnapshotMismatchError)


def test_an_existing_staged_directory_is_never_adopted(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    with (
        parent_of(tmp_path) as base,
        staged_directory(base, "out", native_filesystem()) as stage,
        guarded(root) as (tree, db),
    ):
        os.mkdir("known-hosts", 0o700, dir_fd=stage.fd)
        with pytest.raises(StateError, match="already holds"):
            copy_pins(tree, db, stage)
        assert list((stage.path / "known-hosts").iterdir()) == []
