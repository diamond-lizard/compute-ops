#!/usr/bin/env python3
# Remove the verification workspace only while its name still proves to be ours.
"""Cleanup never replaces a failure that is already being reported."""

import os

from compute_ops.core.state.backup_parent import named
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.schema import StateError


def require_same(parent: int, name: str, fd: int) -> None:
    """Refuse unless the name still refers to the directory held open."""
    if named(parent, name) != directory_identity(fd):
        message = "Verification workspace was replaced; kept untouched"
        raise StateError(message)


def discard(parent: int, name: str, fd: int) -> None:
    """Empty and remove the verified directory, SQLite companions included.

    The name is proven to be this directory before anything is deleted and
    again immediately before it is removed.
    """
    try:
        require_same(parent, name, fd)
        with os.scandir(fd) as entries:
            children = [entry.name for entry in entries]
        for child in children:
            os.unlink(child, dir_fd=fd)
        require_same(parent, name, fd)
        os.rmdir(name, dir_fd=parent)
    except OSError as error:
        message = f"Cannot remove private verification workspace {name}; kept"
        raise StateError(message) from error


def discard_after(error: BaseException, parent: int, name: str, fd: int) -> None:
    """Clean up after a failure, attaching any cleanup failure as a note."""
    try:
        discard(parent, name, fd)
    except StateError as cleanup:
        error.add_note(str(cleanup))
