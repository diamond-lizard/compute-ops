#!/usr/bin/env python3
# Inspect the database and pin evidence under a pinned installation directory.
"""Avoid raw opens of SQLite inodes, even through a second file name."""

import hashlib
import os
import stat
from contextlib import ExitStack
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.managed_paths import (
    open_existing,
    pin_directory,
    private_file,
)
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

DATABASE: Final = "state.sqlite3"


def _readable(directory: int, name: str) -> None:
    """Never ignore a present but unreadable WAL or other SQLite component."""
    if not private_file(directory, name).st_mode & stat.S_IRUSR:
        message = f"Cannot read {name}; restore owner access before opening state"
        raise StateError(message)


def check_database(directory: int, *, staged: bool) -> None:
    """Check SQLite names by stat only; transient companions need not exist."""
    try:
        _readable(directory, DATABASE)
    except FileNotFoundError as error:
        if not staged:
            message = "Missing active state database; restore verified state"
            raise StateError(message) from error
        _companions(directory, empty=True)
    else:
        _companions(directory, empty=False)


def _companions(directory: int, *, empty: bool) -> None:
    """Never create a staging database beside leftover companions."""
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            _readable(directory, DATABASE + suffix)
        except FileNotFoundError:
            continue
        if empty:
            message = "Unexpected SQLite companion in empty staging directory"
            raise StateError(message)


def pin_digest(active: Path, directory: int, slot: int) -> bytes | None:
    """Fingerprint an existing slot for comparison, not as a grant of trust."""
    name = slot_name(slot)
    with ExitStack() as stack:
        pins = pin_directory(stack, active / "known-hosts", directory)
        try:
            fd = open_existing(stack, pins, name)
        except FileNotFoundError:
            return None
        digest = hashlib.sha256()
        while chunk := os.read(fd, 65536):
            digest.update(chunk)
        return digest.digest()
