#!/usr/bin/env python3
# Classify state for non-creating callers without binding, migration or repair.
"""Keep absence distinct from a published database with no current resources."""

import sqlite3
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout import Layout, Status, inspect_layout
from compute_ops.core.state.layout_entries import GUARD, entries
from compute_ops.core.state.managed_paths import pin_directory
from compute_ops.core.state.recovery import Recovery, pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.state_root import existing_root
from compute_ops.core.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class Inspection:
    """Report local evidence only; a writer must recheck under its own lock."""

    layout: Layout
    observed: Stamp | None = None
    recovery: Recovery | None = None


def has_guard(root: Path) -> bool:
    """Tell whether the root holds an installation guard; refuse a damaged layout."""
    with ExitStack() as stack:
        directory = pin_directory(stack, root)
        found = entries(directory)
        if GUARD in found.names:
            return True
        found.require_coordination(directory)
        return False


def inspect_installation(root: Path) -> Inspection:
    """Inspect a guarded snapshot or report absence without preparing a root."""
    try:
        path = existing_root(root)
        if path is None or not has_guard(path):
            return Inspection(Layout(None, None, None))
        return _inspect(path)
    except OSError as error:
        message = f"Cannot inspect installation at {root}; check access and layout"
        raise StateError(message) from error


def _inspect(path: Path) -> Inspection:
    with installation_guard(path) as guard:
        layout = inspect_layout(guard)
        if layout.status is not Status.MANAGED:
            return Inspection(layout)
        with guarded_installation(guard) as tree, snapshot(tree) as db:
            return _recorded(layout, db)


def _recorded(layout: Layout, db: sqlite3.Connection) -> Inspection:
    """Read the stamp and recovery gate; damage there is unusable state too."""
    try:
        return Inspection(layout, stamp(db), pending_recovery(db))
    except sqlite3.Error as error:
        message = "Cannot inspect state; check locks, WAL access and integrity"
        raise StateError(message) from error
