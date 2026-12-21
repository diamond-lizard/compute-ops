#!/usr/bin/env python3
# Classify the outgoing root by names alone without creating anything; never run.
"""Absent and writer-less roots hold no state; a writer root is read under it."""

from contextlib import ExitStack
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.layout_entries import WRITER, entries
from compute_ops.core.state.managed_paths import directory_identity, pin_directory
from compute_ops.core.state.state_root import existing_root

if TYPE_CHECKING:
    from pathlib import Path


class RootKind(StrEnum):
    """Whether the root exists and whether a writer lock file already does."""

    ABSENT = "absent"
    UNLOCKED = "unlocked"
    LOCKED = "locked"


def root_kind(root: Path) -> RootKind:
    """Classify the root by names alone; a damaged managed root refuses."""
    path = existing_root(root)
    if path is None:
        return RootKind.ABSENT
    with ExitStack() as stack:
        directory = pin_directory(stack, path)
        found = entries(directory)
        if WRITER in found.names:
            return RootKind.LOCKED
        found.require_coordination(directory)
    return RootKind.UNLOCKED


def siblings(root: Path) -> tuple[Path, ...]:
    """List every entry beside ``active``; an absent root has none."""
    if not root.exists():
        return ()
    return tuple(sorted(path for path in root.iterdir() if path.name != "active"))


def root_identity(root: Path) -> tuple[int, int] | None:
    """Pin the existing root and return its inode identity, or None if absent."""
    path = existing_root(root)
    if path is None:
        return None
    with ExitStack() as stack:
        return directory_identity(pin_directory(stack, path))
