#!/usr/bin/env python3
# Imported by the CLI commands which show a storage location before changing state.
"""Hold the location shown to an operator and refuse it once it has changed."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from compute_ops.cli.durable_ancestor import durable_ancestor
from compute_ops.cli.storage_text import link_lines, storage_notice
from compute_ops.core.state.state_root import real_root
from compute_ops.types import StateError

if TYPE_CHECKING:
    from compute_ops.cli.durable_ancestor import DurableAncestor
    from compute_ops.core.state.filesystem import Filesystem


def spelled_path(configured: Path) -> Path:
    """Return ``configured`` so that only a link can set it apart from the real path."""
    spelled = configured.absolute()
    # A doubled leading slash is kept by Path, but it is no link.
    if spelled.anchor == "//":
        return Path("/", *spelled.parts[1:])
    return spelled


@dataclass(frozen=True, slots=True)
class ShownStorage:
    """A state directory, what was found above it and how it was looked up.

    ``root`` is where the absolute ``configured`` path really led at the start.
    """

    root: Path
    configured: Path
    ancestor: DurableAncestor
    filesystem: Filesystem

    @classmethod
    def find(cls, *, configured: Path, root: Path, fs: Filesystem) -> ShownStorage:
        """Look up the location to show for ``root``; nothing is changed."""
        return cls(root, spelled_path(configured), durable_ancestor(root, fs), fs)

    def linked(self) -> list[str]:
        """Return the lines naming a link to the root, none without one."""
        return link_lines(self.configured, self.root)

    def notice(self) -> list[str]:
        """Return the lines describing the location, not yet made line-safe."""
        return storage_notice(self.ancestor)

    def require_unchanged(self) -> None:
        """Raise ``StateError`` unless a fresh look finds what was shown.

        The configured path must still lead to the same real directory. Only
        reads; raises ``OSError`` when the location can no longer be read.
        """
        try:
            moved = real_root(self.configured) != self.root
        except StateError:
            moved = True
        if moved or durable_ancestor(self.root, self.filesystem) != self.ancestor:
            message = (
                "The storage location changed after it was shown; no state was "
                "published. Run the command again"
            )
            raise StateError(message)
