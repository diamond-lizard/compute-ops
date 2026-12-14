#!/usr/bin/env python3
# Scope SQLite and pin access to one guarded installation or private staging tree.
"""A writer may use exactly one database path until its guard is released."""

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

from vast_engine.state.installation_access import Installation, access_tree
from vast_engine.state.installation_guard import Guard, installation_guard
from vast_engine.state.locks import WriterLock
from vast_engine.state.schema import StateError
from vast_engine.state.tree_access import pinned_tree

__all__ = ["Installation", "guarded_installation", "installation"]


@contextmanager
def guarded_installation(
    guard: Guard, owner: WriterLock | None = None, *, stage: str | None = None
) -> Iterator[Installation]:
    """Grant scoped access without reacquiring or upgrading the caller's guard."""
    with ExitStack() as stack:
        path, directory, expected = pinned_tree(stack, guard, owner, stage)
        with access_tree(path, guard, directory, expected, owner) as tree:
            yield tree


@contextmanager
def installation(
    root: Path,
    owner: WriterLock | None = None,
    *,
    exclusive: bool = False,
    stage: str | None = None,
) -> Iterator[Installation]:
    """Pin a tree for local use only, with all SQLite handles nested inside."""
    if exclusive and owner is None:
        message = "Exclusive access requires the writer"
        raise StateError(message)
    mode = owner if exclusive else None
    scope = installation_guard(root, exclusive=mode, active_only=stage is None)
    with scope as guard, guarded_installation(guard, owner, stage=stage) as tree:
        yield tree
