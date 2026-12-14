#!/usr/bin/env python3
# Persist publication evidence under the caller's exclusive installation guard.
"""Publish only complete metadata and never confuse failed sync with rollback."""

import os
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from vast_engine.state.filesystem import Filesystem, Mount
from vast_engine.state.installation_guard import Guard
from vast_engine.state.layout_entries import RECEIPT
from vast_engine.state.layout_files import read_receipt
from vast_engine.state.managed_paths import create_lock, private_file, verify_file
from vast_engine.state.native_rename import Move
from vast_engine.state.publication_receipt import Stable, Switch
from vast_engine.state.schema import StateError


@dataclass(frozen=True, slots=True)
class Publication:
    """Carry the guard and checked filesystem for one local critical section."""

    guard: Guard
    fs: Filesystem
    mount: Mount
    protected: tuple[Path, ...] = ()

    @property
    def root(self) -> int:
        """Revalidate writer, guard and mount before a namespace change."""
        self.guard.require_exclusive().activity.require_idle()
        parent = self.guard.directory()
        self.fs.require_mount(parent, self.mount)
        return parent

    def protect(self, name: str) -> None:
        """Never switch or dispose an input or its ancestor, including aliases."""
        path = self.guard.root / name
        resolved = (location.resolve(strict=True) for location in self.protected)
        if any(p.is_relative_to(path) or path.is_relative_to(p) for p in resolved):
            message = f"Protected input overlaps {path}"
            raise StateError(message)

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
        parent = self.root
        name = f"publication-tmp-{uuid4().hex}"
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
        parent = self.root
        before = private_file(parent, RECEIPT)
        actual = read_receipt(self.guard.root, parent)
        same = os.path.samestat(before, private_file(parent, RECEIPT))
        if actual != expected or not same:
            message = "Publication receipt changed; inspect state before proceeding"
            raise StateError(message)


def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    offset = 0
    while offset < len(data):
        written = os.write(fd, view[offset:])
        if not written:
            message = "Incomplete publication metadata write"
            raise StateError(message)
        offset += written
