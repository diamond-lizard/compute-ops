#!/usr/bin/env python3
# Interrupt takeover and abandonment in a disposable publisher with make pytest.
"""A failed switch or cleanup must not become authority for another switch."""

import errno
import os
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_support import publish_copy, storage
from state_support import ACCOUNT

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication import ensure_bound, finish_publication
from compute_ops.core.state.publication_receipt import Phase, Stable, Switch
from compute_ops.core.state.publication_restart import DisposalPendingError
from compute_ops.core.state.publication_switch import UncertainPublicationError

if TYPE_CHECKING:
    from pathlib import Path


def test_failed_active_sync_never_retries_rename(tmp_path: Path) -> None:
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

    media = storage(tmp_path, replace(native, rename=rename, sync_directory=fail))
    with writer(root, create=True) as owner:
        with pytest.raises(UncertainPublicationError):
            ensure_bound(owner, media, lambda: ACCOUNT)
        pending = inspect_installation(root).layout
        assert pending.status is Status.INTERRUPTED
        resolved = finish_publication(owner, storage(tmp_path))
        assert resolved is not None
        assert resolved.installation_id == pending.active
    assert moves == [Move.EXCLUSIVE]


def test_disposal_failure_retains_the_switched_receipt(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    native = native_filesystem()

    def fail(fd: int) -> None:
        witness = (root / RECEIPT).read_bytes()
        if b" switched " in witness and not os.path.samestat(root.stat(), os.fstat(fd)):
            raise OSError(errno.EIO, "cannot synchronize disposal")
        native.sync_directory(fd)

    media = storage(tmp_path, replace(native, sync_directory=fail))
    with pytest.raises(DisposalPendingError, match="disposal pending"):
        publish_copy(root, first, media)
    pending = inspect_installation(root).layout.receipt
    assert isinstance(pending, Switch)
    assert pending.phase is Phase.SWITCHED
    assert (root / f"stage-{pending.token}" / MARKER).exists()
    with writer(root) as owner:
        assert finish_publication(owner, storage(tmp_path)) is not None
    assert inspect_installation(root).layout.receipt == Stable(pending.incoming)
