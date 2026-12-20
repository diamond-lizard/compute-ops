#!/usr/bin/env python3
# Prove a pinned destination parent is outside the live installation.
"""Climb '..' one descriptor at a time; compare identities, never spellings."""

import os
from typing import Final

from compute_ops.core.state.backup_destination_live import Identity, Live, identity
from compute_ops.core.state.schema import StateError

_UP: Final = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
_DEPTH: Final = 4096


def _above(fd: int) -> tuple[int, Identity]:
    """Open the parent of an owned descriptor, closing the child either way."""
    try:
        parent = os.open("..", _UP, dir_fd=fd)
    finally:
        os.close(fd)
    try:
        return parent, identity(os.fstat(parent))
    except BaseException:
        os.close(parent)
        raise


def ancestry(fd: int) -> frozenset[Identity]:
    """Identify a directory and each ancestor up to the filesystem root."""
    chain = [identity(os.fstat(fd))]
    current = os.dup(fd)
    for _ in range(_DEPTH):
        try:
            current, above = _above(current)
        except OSError as error:
            message = "Cannot establish the ancestry of the backup destination"
            raise StateError(message) from error
        if above == chain[-1]:
            os.close(current)
            return frozenset(chain)
        chain.append(above)
    os.close(current)
    message = "Backup destination is nested too deeply to verify"
    raise StateError(message)


def require_outside(fd: int, live: Live) -> None:
    """Refuse the live tree, its aliases and any root parent but ``backups`` itself."""
    chain = ancestry(fd)
    if chain & live.active:
        message = "Backup destination overlaps the live installation"
        raise StateError(message)
    if live.root in chain and identity(os.fstat(fd)) != live.backups:
        message = (
            "Backup destination under the state root must be its private "
            "backups directory itself"
        )
        raise StateError(message)
