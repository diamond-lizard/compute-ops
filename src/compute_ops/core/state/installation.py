#!/usr/bin/env python3
# Scope SQLite and pin access to one guarded installation or private staging tree.
"""A writer may use exactly one database path until its guard is released."""

from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.installation_access import Installation, access_tree
from compute_ops.core.state.installation_guard import Guard, installation_guard
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.tree_access import Reserved, pinned_tree

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock


__all__ = ["Installation", "guarded_installation", "installation"]


@contextmanager
def guarded_installation(
    guard: Guard, owner: WriterLock | None = None, *, stage: Reserved | None = None
) -> Iterator[Installation]:
    """Grant scoped access without reacquiring or upgrading the caller's guard."""
    with ExitStack() as stack:
        pinned = pinned_tree(stack, guard, owner, stage)
        with access_tree(guard, pinned, owner) as tree:
            yield tree


@contextmanager
def installation(
    root: Path, owner: WriterLock | None = None, *, exclusive: bool = False
) -> Iterator[Installation]:
    """Pin the active tree for local use only, with SQLite handles nested inside."""
    if exclusive and owner is None:
        message = "Exclusive access requires the writer"
        raise StateError(message)
    mode = owner if exclusive else None
    scope = installation_guard(root, exclusive=mode, active_only=True)
    with scope as guard, guarded_installation(guard, owner) as tree:
        yield tree
