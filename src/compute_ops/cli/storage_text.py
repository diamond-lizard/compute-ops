#!/usr/bin/env python3
# Imported by the questions which show where state is, or will be, stored.
"""Word the storage location; paths are not sanitised.

Every line is returned on its own, so the caller passes each through
``line_safe`` and a path can never break the layout.
"""

from typing import TYPE_CHECKING

from compute_ops.cli.ancestor_climb import ClimbStop

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.cli.durable_ancestor import DurableAncestor

_STORAGE = (
    "The state directory must be on a local disk that keeps its contents and is",
    "at the same path after every restart. This program does not check that, or",
    "the source of any bind mount, so both are up to you.",
)
_FOUND = "This program found that the state directory is on this storage"
_HEADS = {
    ClimbStop.MOUNT_EDGE: (f"{_FOUND}, where a", "mount begins:"),
    ClimbStop.NAMESPACE_ROOT: (f"{_FOUND}, the root of", "the filesystem:"),
}
# Why the parent entry of the storage was not verified.
_REASONS = {
    ClimbStop.UNREADABLE: "directory above it, which cannot be read:",
    ClimbStop.DEVICE_CHANGE: (
        "directory above it, which is on another device under the same mount:"
    ),
}


def link_lines(configured: Path, root: Path) -> list[str]:
    """Name the configured path when it leads to ``root`` through a link.

    ``configured`` must be absolute, free of ``..`` and start with one slash,
    so that a difference from the real ``root`` can only come from a link.
    """
    if configured == root:
        return []
    return [
        "Your state_dir setting means this path, which leads to the state directory",
        "through a symbolic link:",
        f"  {configured}",
    ]


def storage_notice(ancestor: DurableAncestor) -> list[str]:
    """Return the lines of consent text about ``ancestor``."""
    head = _HEADS.get(ancestor.stop, (f"{_FOUND}:",))
    lines = [*_STORAGE, *head, f"  {ancestor.path}"]
    if not ancestor.requires_declaration:
        return lines
    return [
        *lines,
        "This program does not check or sync the entry for that storage in the",
        _REASONS[ancestor.stop],
        f"  {ancestor.path.parent}",
        "Answering yes also declares that this entry was set up and synced before now,",
        "so that it survives a crash. If you cannot declare that, answer no.",
    ]
