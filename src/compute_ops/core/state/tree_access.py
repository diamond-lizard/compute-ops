#!/usr/bin/env python3
# Pin and classify installation trees under an already-held guard.
"""Separate private stage access from the one published installation."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.core.state.layout import Layout, inspect_layout, pin_layout
from compute_ops.core.state.layout_entries import STAGE
from compute_ops.core.state.layout_files import require_children
from compute_ops.core.state.managed_paths import directory_identity, pin_directory
from compute_ops.core.state.publication_receipt import Switch
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.locks import WriterLock


class Reserved(Protocol):
    """Identify a stage by the reservation that created it, never by its name."""

    @property
    def token(self) -> str:
        """Return the canonical staging token."""

    @property
    def inode(self) -> tuple[int, int]:
        """Return the directory identity recorded when it was reserved."""


def classify(guard: Guard) -> Layout:
    """Report an unreadable root layout as state, never as a raw system error."""
    try:
        return inspect_layout(guard)
    except OSError as error:
        message = f"Cannot inspect installation at {guard.root}; inspect layout"
        raise StateError(message) from error


def _stage(guard: Guard, owner: WriterLock | None, stage: Reserved) -> Path:
    if owner is None or guard.require_exclusive() is not owner:
        message = "Private staging requires the same exclusive writer"
        raise StateError(message)
    owner.activity.require_idle()
    owner.activity.require_stage(stage.token, stage.inode)
    layout = inspect_layout(guard)
    if layout.stage != stage.token or isinstance(layout.receipt, Switch):
        message = "Expected the reserved staging directory before publication"
        raise StateError(message)
    return guard.root / (STAGE + stage.token)


def _pin_stage(
    stack: ExitStack, guard: Guard, owner: WriterLock | None, stage: Reserved
) -> tuple[Path, int]:
    path = _stage(guard, owner, stage)
    directory = pin_directory(stack, path, guard.directory())
    if directory_identity(directory) != stage.inode:
        message = f"Staging directory changed since its reservation: {path}"
        raise StateError(message)
    return path, directory


def pinned_tree(
    stack: ExitStack, guard: Guard, owner: WriterLock | None, stage: Reserved | None
) -> tuple[Path, int, str | None]:
    """Pin the checked installation and bind its marker to this grant."""
    if owner is not None:
        owner.require_root(guard.root)
    try:
        if stage is not None:
            path, directory = _pin_stage(stack, guard, owner, stage)
            return path, directory, None
        path = guard.root / "active"
        layout, pinned = pin_layout(stack, guard)
        directory, expected = layout.require_active(guard.root, pinned)
        require_children(path, directory)
    except OSError as error:
        message = f"Cannot access installation at {guard.root}; inspect layout"
        raise StateError(message) from error
    return path, directory, expected
