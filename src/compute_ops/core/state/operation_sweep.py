#!/usr/bin/env python3
# Remove the lock files of finished operations before a new one is recorded.
"""A file goes only when its recorded operation can never need it again."""

import sqlite3
from contextlib import suppress
from typing import TYPE_CHECKING

from compute_ops.core.state import operation_locks
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.operation_ids import lock_name
from compute_ops.core.state.operation_state import obsolete
from compute_ops.core.state.schema import StateError
from compute_ops.core.stderr_line import warn_on_stderr

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.locks import WriterLock


def sweep(owner: WriterLock, *, warn: Callable[[str], None] = warn_on_stderr) -> None:
    """Take a guard of its own; a failure is one warning, never the caller's."""
    try:
        with installation(owner.root, owner, exclusive=True) as tree:
            failed = _remove(tree, _finished(tree))
    except (StateError, OSError, sqlite3.Error) as error:
        warn(f"Could not check for old operation lock files: {error}")
        return
    if failed:
        warn(f"Could not remove old operation lock files: {'; '.join(failed)}")


def _finished(tree: Installation) -> list[str]:
    """Decide in one snapshot which of the files present are no longer needed."""
    names = sorted(operation_locks.names(tree))
    with snapshot(tree) as db:
        found = [_unneeded(db, name) for name in names]
    return [op_id for op_id in found if op_id is not None]


def _unneeded(db: sqlite3.Connection, name: str) -> str | None:
    """Return the identity of a file whose recorded operation is obsolete."""
    op_id = name.removesuffix(".lock")
    with suppress(StateError):  # another name is not an operation's file
        if lock_name(op_id) == name and obsolete(db, op_id):
            return op_id
    return None


def _remove(tree: Installation, finished: list[str]) -> list[str]:
    """Remove each idle file, naming those which have to stay and why."""
    failed: list[str] = []
    for op_id in finished:
        try:
            operation_locks.remove_idle(tree, op_id)
        except (StateError, OSError) as error:
            failed.append(f"{lock_name(op_id)} ({error})")
    return failed
