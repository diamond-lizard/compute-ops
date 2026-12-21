#!/usr/bin/env python3
# Separate refused, published and unknown publication results.
"""Real filesystem faults at each boundary; never a false not-installed."""

import errno
import os
from dataclasses import replace
from typing import TYPE_CHECKING

from publication_support import storage
from restore_install_scenes import plain
from restore_install_script import Script
from restore_install_support import Setup, ident, run
from restore_stage_fixtures import consistent

from compute_ops.core.recovery.install_kinds import NextStep
from compute_ops.core.recovery.install_published import (
    InstalledDisposalPending,
    PublicationUncertain,
)
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.layout_entries import RECEIPT
from compute_ops.core.state.publication_receipt import Phase, Switch

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.native_rename import Move


def test_disposal_failure_after_the_switch_is_reported_as_installed(
    tmp_path: Path,
) -> None:
    fx = consistent(tmp_path)
    plain(tmp_path)
    root = tmp_path / "state"
    native = native_filesystem()

    def fail(fd: int) -> None:
        switched = b" switched " in (root / RECEIPT).read_bytes()
        if switched and not os.path.samestat(root.stat(), os.fstat(fd)):
            raise OSError(errno.EIO, "cannot synchronize disposal")
        native.sync_directory(fd)

    media = storage(tmp_path, replace(native, sync_directory=fail))
    result = run(tmp_path, fx, Script(root), Setup(media=media))
    assert isinstance(result, InstalledDisposalPending)
    assert result.next_step is NextStep.INSPECT_DISPOSAL
    pending = inspect_installation(root).layout.receipt
    assert isinstance(pending, Switch)
    assert pending.phase is Phase.SWITCHED
    assert ident(root) == result.staged.evidence.stamp.installation_id
    assert result.stage == root / f"stage-{pending.token}"


def test_unknown_exchange_is_never_reported_as_not_installed(tmp_path: Path) -> None:
    fx = consistent(tmp_path)
    root = tmp_path / "state"
    native = native_filesystem()
    moves: list[Move] = []

    def rename(fd: int, src: str, dest: str, mode: Move) -> None:
        native.rename(fd, src, dest, mode)
        if dest == "active":
            moves.append(mode)

    def fail(fd: int) -> None:
        if moves:
            raise OSError(errno.EIO, "ambiguous effect")
        native.sync_directory(fd)

    fs = replace(native, rename=rename, sync_directory=fail)
    result = run(tmp_path, fx, Script(root), Setup(media=storage(tmp_path, fs)))
    assert isinstance(result, PublicationUncertain)
    assert result.path == root
    assert len(moves) == 1
    assert inspect_installation(root).layout.status is Status.INTERRUPTED
