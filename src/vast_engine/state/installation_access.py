#!/usr/bin/env python3
# Scope SQLite and pin access to one guarded installation or private staging tree.
"""A writer may use exactly one database path until its guard is released."""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.state import sqlite_runtime
from vast_engine.state.installation_files import DATABASE, check_database, pin_digest
from vast_engine.state.managed_paths import verify_directory
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from vast_engine.state.installation_guard import Guard
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.write_slot import WriteSlot


@dataclass(slots=True)
class _Access:
    """Bind the path grant to the actual scope rather than a copied value."""

    guard: Guard
    directory: int
    owner: WriterLock | None
    grant: Installation | None = None


@dataclass(frozen=True, slots=True, eq=False)
class Installation:
    """Borrow local files while G excludes replacement of their common tree."""

    _tree: Path
    _access: _Access
    installation_id: str | None

    def directory(self, *, exclusive: bool = False) -> int:
        """Check the grant and return the borrowed tree descriptor."""
        access = self._access
        if access.grant is not self:
            message = "Expired or copied installation access"
            raise StateError(message)
        access.guard.directory()
        if exclusive:
            access.guard.require_exclusive()
        verify_directory(self._tree, access.directory)
        return access.directory

    @property
    def path(self) -> Path:
        """Return the checked database name inside this scope only."""
        check_database(self.directory(), staged=self.installation_id is None)
        return self._tree / DATABASE

    def require_writer(self, path: Path) -> WriteSlot:
        """Implement the connection policy without granting sibling access."""
        owner = self._access.owner
        if owner is None or path != self.path:
            message = "Writer required for this exact installation database"
            raise StateError(message)
        owner.require_root(self._tree.parent)
        return owner.write_slot

    def pin(self, slot: int) -> bytes | None:
        """Read comparable local pin evidence, never a host-key decision."""
        return pin_digest(self._tree, self.directory(), slot)


@contextmanager
def _access_tree(
    check: sqlite_runtime.Check,
    guard: Guard,
    pinned: tuple[Path, int, str | None],
    owner: WriterLock | None = None,
) -> Iterator[Installation]:
    """Expire a pinned grant on exit; switch verification receives no writer."""
    check()
    path, directory, expected = pinned
    if owner is not None and expected is not None:
        owner.require_root(guard.root)
        try:
            owner.sync_directory(guard.directory())
        except OSError as error:
            message = f"Cannot sync publication at {guard.root}; inspect before writing"
            raise StateError(message) from error
    access = _Access(guard, directory, owner)
    access.grant = Installation(path, access, expected)
    try:
        yield access.grant
    finally:
        access.grant = None


access_tree = sqlite_runtime.bind_runtime(_access_tree)
