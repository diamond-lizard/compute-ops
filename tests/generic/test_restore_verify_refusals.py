#!/usr/bin/env python3
# Refuse unsafe, extra, missing or corrupted backup inputs without touching them.
"""Every refusal leaves the source byte-identical and the scratch parent empty."""

import os
from typing import TYPE_CHECKING

import pytest
from restore_verify_support import MANIFEST, Fixture, make, refuse

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.restore_verify import verify_backup
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def _extra(fx: Fixture) -> None:
    (fx.backup / "notes.txt").write_bytes(b"x")


def _missing(fx: Fixture) -> None:
    (fx.backup / NAME).unlink()


def _symlink(fx: Fixture) -> None:
    (fx.backup / MANIFEST).unlink()
    (fx.backup / MANIFEST).symlink_to(fx.scratch)


def _fifo(fx: Fixture) -> None:
    (fx.backup / MANIFEST).unlink()
    os.mkfifo(fx.backup / MANIFEST, 0o600)


def _hardlink(fx: Fixture) -> None:
    os.link(fx.backup / NAME, fx.scratch.parent / "alias")


def _open_mode(fx: Fixture) -> None:
    (fx.backup / MANIFEST).chmod(0o644)


def _open_directory(fx: Fixture) -> None:
    fx.backup.chmod(0o755)


def _hosts_entry_dir(fx: Fixture) -> None:
    pin = fx.backup / "known-hosts" / fx.slot
    pin.unlink()
    pin.mkdir(mode=0o700)


@pytest.mark.parametrize(
    "damage",
    [
        _extra,
        _missing,
        _symlink,
        _fifo,
        _hardlink,
        _open_mode,
        _open_directory,
    ],
)
def test_unsafe_source_is_refused_unchanged(
    tmp_path: Path, damage: Callable[[Fixture], None]
) -> None:
    fx = make(tmp_path)
    damage(fx)
    refuse(fx, StateError, ".")


def test_source_path_that_is_a_link_is_refused(tmp_path: Path) -> None:
    fx = make(tmp_path)
    link = tmp_path / "link"
    link.symlink_to(fx.backup)
    with pytest.raises(StateError, match="Cannot open the backup"):
        verify_backup(link, fx.scratch)


def test_declared_pin_that_is_a_directory_fails_type_validation(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    _hosts_entry_dir(fx)
    error = refuse(fx, StateError, "private state directory or file")
    assert not isinstance(error, SnapshotMismatchError)
