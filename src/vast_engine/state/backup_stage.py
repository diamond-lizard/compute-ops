#!/usr/bin/env python3
# Publish one verified private stage with a native no-replace rename.
"""Report success only for a synced final entry; keep every uncertain outcome."""

from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING

from vast_engine.state.backup_diagnostics import (
    Where,
    locate,
    publication_failure,
    unconfirmed,
)
from vast_engine.state.backup_parent import Parent, named, require_absent, verify_parent
from vast_engine.state.managed_paths import directory_identity
from vast_engine.state.native_rename import Move
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.filesystem import Filesystem, Mount


class Outcome(Enum):
    """Only OPEN may be discarded; the other states are never deleted."""

    OPEN = auto()
    PUBLISHED = auto()
    UNCERTAIN = auto()


@dataclass(slots=True)
class StagedDirectory:
    """The pinned stage; its path and descriptor are for assembly while open."""

    path: Path
    fd: int
    name: str
    parent: Parent
    final: str
    mount: Mount
    identity: tuple[int, int]
    filesystem: Filesystem
    outcome: Outcome = Outcome.OPEN

    def verify(self) -> None:
        """Require the same parent, mounts and stage inode before any change."""
        verify_parent(self.parent)
        self.filesystem.require_mount(self.parent.fd, self.mount)
        self.filesystem.require_mount(self.fd, self.mount)
        actual = named(self.parent.fd, self.name)
        if not actual == self.identity == directory_identity(self.fd):
            message = f"Backup stage changed during use: {self.path}"
            raise StateError(message)

    def publish(self) -> Path:
        """Rename once without replacing; return after the parent entry is synced."""
        if self.outcome is not Outcome.OPEN:
            message = "Backup stage was already published or is uncertain"
            raise StateError(message)
        self.verify()
        parent = self.parent.fd
        require_absent(parent, self.final)
        try:
            self.filesystem.sync_directory(self.fd)
            self.outcome = Outcome.UNCERTAIN
            self.filesystem.rename(parent, self.name, self.final, Move.EXCLUSIVE)
        except OSError as error:
            raise self._failed() from error
        return self._confirm()

    def _failed(self) -> StateError:
        """Reopen only a provably unmoved stage; say where the data is."""
        where = locate(self.parent.fd, self.name, self.identity)
        if where is Where.UNMOVED:
            self.outcome = Outcome.OPEN
        final = self.parent.path / self.final
        return StateError(publication_failure(where, self.path, final))

    def _require_output(self) -> None:
        parent = self.parent.fd
        if named(parent, self.final) != self.identity or named(parent, self.name):
            message = "Backup output identity differs after rename"
            raise StateError(message)
        self.filesystem.sync_directory(parent)

    def _confirm(self) -> Path:
        """Prove the final name is the stage inode, then persist the parent."""
        final = self.parent.path / self.final
        try:
            self._require_output()
            verify_parent(self.parent)
        except (OSError, StateError) as error:
            message = unconfirmed(final)
            raise StateError(message) from error
        self.outcome = Outcome.PUBLISHED
        return final
