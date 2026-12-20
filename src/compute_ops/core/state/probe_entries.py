#!/usr/bin/env python3
# Own disposable publication probe entries by inode, never by prefix alone.
"""Keep handles until cleanup so an uncertain rename cannot redirect deletion."""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.managed_paths import create_lock, entry, verify_file
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem, Mount


_PAYLOAD: Final = "proof"


@dataclass(frozen=True, slots=True)
class ProbeRoot:
    """Keep each proof on the selected pinned filesystem."""

    path: Path
    fd: int
    mount: Mount
    fs: Filesystem


@dataclass(slots=True)
class Sample:
    """Track precisely the directory and optional file created in this attempt."""

    root: ProbeRoot
    fd: int
    payload: int | None = None

    def populate(self, stack: ExitStack, data: bytes) -> None:
        """Create real content and require successful file and directory barriers."""
        fd = create_lock(stack, self.fd, _PAYLOAD)
        self.payload = fd
        self.root.fs.require_mount(fd, self.root.mount)
        if os.write(fd, data) != len(data):
            message = "Short filesystem probe write"
            raise StateError(message)
        self.root.fs.sync_file(fd)
        self.root.fs.sync_directory(self.fd)

    def verify(self, name: str, data: bytes) -> None:
        """Check the named inode and corresponding directory and file contents."""
        self._require_name(name)
        with os.scandir(self.fd) as entries:
            names = [item.name for item in entries]
        expected = [] if self.payload is None else [_PAYLOAD]
        if names != expected:
            message = "Unexpected contents in probe directory"
            raise StateError(message)
        if self.payload is None:
            return
        verify_file(self.fd, _PAYLOAD, self.payload)
        if os.pread(self.payload, len(data) + 1, 0) != data:
            message = "Atomic rename did not preserve probe data"
            raise StateError(message)

    def _require_name(self, name: str) -> None:
        named = entry(self.root.fd, name)
        if not os.path.samestat(named, os.fstat(self.fd)):
            message = "Unexpected probe directory identity after atomic rename"
            raise StateError(message)

    def remove(self, names: tuple[str, ...]) -> None:
        """Find our own inode even after a rename followed by a sync failure."""
        name = next((n for n in names if self._matches(n)), None)
        if name is None:
            message = "Cannot identify probe directory; inspect the state root"
            raise StateError(message)
        self._discard(name)

    def _matches(self, name: str) -> bool:
        try:
            return os.path.samestat(entry(self.root.fd, name), os.fstat(self.fd))
        except FileNotFoundError:
            return False

    def _discard(self, name: str) -> None:
        if self.payload is not None:
            verify_file(self.fd, _PAYLOAD, self.payload)
            os.unlink(_PAYLOAD, dir_fd=self.fd)
        self._require_name(name)
        os.rmdir(name, dir_fd=self.root.fd)
