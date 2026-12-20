#!/usr/bin/env python3
# Observe receipt changes over real disposable filesystems in publication tests.
"""Fail the directory barrier, not the receipt replacement or removal."""

import errno
import os
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from publication_support import storage

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.layout_entries import RECEIPT
from compute_ops.core.state.publication_receipt import Switch, parse_receipt

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem
    from compute_ops.core.state.native_rename import Move
    from compute_ops.core.state.publication_context import Storage


def receipt_phase(root: Path, fd: int) -> str | None:
    """Observe only barriers for the pinned root, not its children or ancestors."""
    if not os.path.samestat(os.fstat(fd), root.stat()):
        return None
    try:
        data = (root / RECEIPT).read_bytes()
    except FileNotFoundError:
        return "absent"
    receipt = parse_receipt(data)
    return receipt.phase.value if isinstance(receipt, Switch) else "stable"


@dataclass(slots=True)
class ReceiptBarrier:
    """Arm only after seeing a transition, not on the original stable state."""

    root: Path
    native: Filesystem = field(default_factory=native_filesystem)
    pending: bool = False
    blocked: bool = True
    moves: list[Move] = field(default_factory=list)
    confirmed: list[str] = field(default_factory=list)

    def storage(self) -> Storage:
        """Wrap only the real directory synchronization and rename operations."""
        fs = replace(self.native, rename=self.rename, sync_directory=self.sync)
        return storage(self.root.parent, fs)

    def rename(self, fd: int, source: str, target: str, mode: Move) -> None:
        """Distinguish publication from disposable capability probes."""
        self.native.rename(fd, source, target, mode)
        if target == "active":
            self.moves.append(mode)

    def sync(self, fd: int) -> None:
        """Keep refusing final root synchronization across writer lifetimes."""
        phase = receipt_phase(self.root, fd)
        if phase in ("prepared", "switched"):
            self.pending = True
        if phase is None or not self.pending or phase not in ("stable", "absent"):
            self.native.sync_directory(fd)
            return
        if self.blocked:
            raise OSError(errno.EIO, "final receipt sync failed")
        self.native.sync_directory(fd)
        self.confirmed.append(phase)
