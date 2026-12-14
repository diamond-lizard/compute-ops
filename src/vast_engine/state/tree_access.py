#!/usr/bin/env python3
# Pin and classify installation trees under an already-held guard.
"""Separate private stage access from the one published installation."""

from contextlib import ExitStack
from pathlib import Path

from vast_engine.state.installation_guard import Guard
from vast_engine.state.layout import inspect_layout, pin_layout
from vast_engine.state.layout_entries import STAGE
from vast_engine.state.layout_files import require_children
from vast_engine.state.locks import WriterLock
from vast_engine.state.managed_paths import pin_directory
from vast_engine.state.publication_receipt import Switch, identity
from vast_engine.state.schema import StateError


def _stage(guard: Guard, owner: WriterLock | None, name: str) -> Path:
    if owner is None or guard.require_exclusive() is not owner:
        message = "Private staging requires the same exclusive writer"
        raise StateError(message)
    owner.activity.require_idle()
    try:
        token = identity(name.removeprefix(STAGE))
    except StateError as error:
        message = "Expected a private staging directory"
        raise StateError(message) from error
    layout = inspect_layout(guard)
    if (
        name != STAGE + token
        or layout.stage != token
        or isinstance(layout.receipt, Switch)
    ):
        message = "Expected the reserved staging directory before publication"
        raise StateError(message)
    return guard.root / name


def pinned_tree(
    stack: ExitStack, guard: Guard, owner: WriterLock | None, stage: str | None
) -> tuple[Path, int, str | None]:
    """Pin the checked installation and bind its marker to this grant."""
    if owner is not None:
        owner.require_root(guard.root)
    try:
        if stage is not None:
            path = _stage(guard, owner, stage)
            return path, pin_directory(stack, path, guard.directory()), None
        path = guard.root / "active"
        layout, pinned = pin_layout(stack, guard)
        directory, expected = layout.require_active(guard.root, pinned)
        require_children(path, directory)
    except OSError as error:
        message = f"Cannot access installation at {guard.root}; inspect layout"
        raise StateError(message) from error
    return path, directory, expected
