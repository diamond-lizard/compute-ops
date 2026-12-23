#!/usr/bin/env python3
# Imported by the CLI commands which show a storage location before changing state.
"""Hold the location shown to an operator and refuse it once it has changed."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.cli.durable_ancestor import durable_ancestor, storage_notice
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.cli.durable_ancestor import DurableAncestor
    from compute_ops.core.state.filesystem import Filesystem


@dataclass(frozen=True, slots=True)
class ShownStorage:
    """A state directory, what was found above it and how it was looked up."""

    root: Path
    ancestor: DurableAncestor
    filesystem: Filesystem

    @classmethod
    def find(cls, root: Path, filesystem: Filesystem) -> ShownStorage:
        """Look up the location to show for ``root``; nothing is changed."""
        return cls(root, durable_ancestor(root, filesystem), filesystem)

    def notice(self) -> str:
        """Return the text describing the location, not yet made line-safe."""
        return storage_notice(self.ancestor)

    def require_unchanged(self) -> None:
        """Raise ``StateError`` unless a fresh look finds what was shown.

        Only reads; raises ``OSError`` when the location can no longer be read.
        """
        if durable_ancestor(self.root, self.filesystem) != self.ancestor:
            message = (
                "The storage location changed after it was shown; no state was "
                "published. Run the command again"
            )
            raise StateError(message)
