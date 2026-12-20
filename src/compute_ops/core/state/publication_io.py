#!/usr/bin/env python3
# Persist publication evidence under the caller's exclusive installation guard.
"""Publish only complete metadata and never confuse failed sync with rollback."""

import os
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.layout_entries import RECEIPT
from compute_ops.core.state.layout_files import read_receipt
from compute_ops.core.state.managed_paths import create_lock, private_file, verify_file
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.database import SnapshotReader
    from compute_ops.core.state.filesystem import Filesystem, Mount
    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.publication_inputs import Protection
    from compute_ops.core.state.publication_receipt import Stable, Switch


@dataclass(frozen=True, slots=True)
class Publication:
    """Carry the guard and checked filesystem for one local critical section."""

    guard: Guard
    fs: Filesystem
    mount: Mount
    protected: Protection
    incoming_snapshot: SnapshotReader = snapshot

    @property
    def root(self) -> int:
        """Revalidate writer, guard and mount before a namespace change."""
        self.guard.require_exclusive().activity.require_idle()
        parent = self.guard.directory()
        self.fs.require_mount(parent, self.mount)
        return parent

    def protect(self, name: str) -> None:
        """Never switch or dispose an input or its ancestor, including aliases."""
        self.protected.require_separate(self.guard.root, name)

    def write(self, parent: int, name: str, data: bytes) -> os.stat_result:
        """Sync and close an exclusively created component before publication."""
        if name in ("", ".", "..") or "/" in name or "\x00" in name:
            message = "Expected a single publication filename"
            raise StateError(message)
        with ExitStack() as stack:
            fd = create_lock(stack, parent, name)
            self.fs.require_mount(fd, self.mount)
            _write_all(fd, data)
            self.fs.sync_file(fd)
            verify_file(parent, name, fd)
            return os.fstat(fd)

    def persist(self, before: Stable | Switch | None, after: Stable | Switch) -> None:
        """Replace only the witnessed receipt, then sync the parent."""
        if before is None:
            self.protect(RECEIPT)
        else:
            self.require_receipt(before)
        parent, name = self.root, f"publication-tmp-{uuid4().hex}"
        expected = self.write(parent, name, after.encode())
        if not os.path.samestat(expected, private_file(parent, name)):
            message = "Temporary receipt changed before publication"
            raise StateError(message)
        if before is None:
            self.fs.switch(self.guard, name, RECEIPT, Move.EXCLUSIVE)
        else:
            self.require_receipt(before)
            os.replace(name, RECEIPT, src_dir_fd=parent, dst_dir_fd=parent)
            self.fs.sync_directory(parent)
        self.require_receipt(after)

    def require_receipt(self, expected: Stable | Switch) -> None:
        """Do not overwrite a moved receipt even if it has the same contents."""
        fd = self.root
        self.protect(RECEIPT)
        before = private_file(fd, RECEIPT)
        self.protected.exclude(before)
        same = read_receipt(self.guard.root, fd) == expected
        if not same or not os.path.samestat(before, private_file(fd, RECEIPT)):
            message = "Publication receipt changed; inspect state before proceeding"
            raise StateError(message)


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        written = os.write(fd, view)
        if not written:
            message = "Incomplete publication metadata write"
            raise StateError(message)
        view = view[written:]
