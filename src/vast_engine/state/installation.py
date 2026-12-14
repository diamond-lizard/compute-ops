#!/usr/bin/env python3
# Scope SQLite and pin access to one guarded installation or private staging tree.
"""A writer may use exactly one database path until its guard is released."""

import re
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

from vast_engine.state.installation_files import DATABASE, check_database, pin_digest
from vast_engine.state.installation_guard import Guard, installation_guard
from vast_engine.state.locks import WriterLock
from vast_engine.state.managed_paths import pin_directory, verify_directory
from vast_engine.state.schema import StateError


@dataclass(slots=True)
class _Access:
    """Bind the path grant to the actual scope rather than a copied value."""

    guard: Guard
    directory: int
    owner: WriterLock | None
    grant: "Installation | None" = None


@dataclass(frozen=True, slots=True, eq=False)
class Installation:
    """Borrow local files while G excludes replacement of their common tree."""

    _tree: Path
    _access: _Access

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
        check_database(self.directory(), staged=self._tree.name != "active")
        return self._tree / DATABASE

    def require_writer(self, path: Path) -> None:
        """Implement the connection policy without granting sibling access."""
        owner = self._access.owner
        if owner is None or path != self.path:
            message = "Writer required for this exact installation database"
            raise StateError(message)
        owner.require_root(self._tree.parent)

    def pin(self, slot: int) -> bytes | None:
        """Read comparable local pin evidence, never a host-key decision."""
        return pin_digest(self._tree, self.directory(), slot)


@contextmanager
def installation(
    root: Path,
    owner: WriterLock | None = None,
    *,
    exclusive: bool = False,
    stage: str | None = None,
) -> Iterator[Installation]:
    """Pin a tree for local use only, with all SQLite handles nested inside."""
    if owner is not None:
        owner.require_root(root)
    if exclusive and owner is None:
        message = "Exclusive access requires the writer"
        raise StateError(message)
    if stage is not None and not (
        exclusive and re.fullmatch(r"stage-[0-9a-f]{32}", stage)
    ):
        message = "Expected exclusive access to a private staging directory"
        raise StateError(message)
    mode = owner if exclusive else None
    scope = installation_guard(root, exclusive=mode, active_only=stage is None)
    with scope as guard, ExitStack() as stack:
        tree = guard.root / (stage or "active")
        try:
            directory = pin_directory(stack, tree, guard.directory())
        except OSError as error:
            message = f"Cannot access installation {tree}; check layout and permissions"
            raise StateError(message) from error
        access = _Access(guard, directory, owner)
        access.grant = Installation(tree, access)
        try:
            yield access.grant
        finally:
            access.grant = None
