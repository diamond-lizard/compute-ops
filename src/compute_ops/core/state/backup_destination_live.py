#!/usr/bin/env python3
# Identify live installation objects that a backup destination must avoid.
"""Read device and inode identities through the borrowed descriptors only."""

import os
import stat
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.layout_entries import STAGE
from compute_ops.core.state.managed_paths import entry
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.installation_access import Installation
    from compute_ops.core.state.locks import WriterLock

type Identity = tuple[int, int]


def identity(info: os.stat_result) -> Identity:
    """Name an object by device and inode, never by path or mount ID."""
    return info.st_dev, info.st_ino


@dataclass(frozen=True, slots=True)
class Live:
    """Directories that may not contain or alias a backup destination."""

    root: Identity
    active: frozenset[Identity]
    backups: Identity | None


def _stages(directory: int) -> set[Identity]:
    """Protect interrupted stage directories at the root, however spelled."""
    return {
        identity(entry(directory, name))
        for name in os.listdir(directory)
        if name.casefold().startswith(STAGE)
    }


def _private_backups(directory: int) -> Identity | None:
    """Trust only a real, owner-private backups directory."""
    try:
        info = entry(directory, "backups")
    except FileNotFoundError:
        return None
    private = info.st_uid == os.geteuid() and not info.st_mode & 0o077
    return identity(info) if stat.S_ISDIR(info.st_mode) and private else None


def observe_live(owner: WriterLock, tree: Installation) -> Live:
    """Read identities through the borrowed descriptors and keep neither."""
    try:
        root = owner.require_root(owner.root)
        base = tree.directory()
        objects = {identity(os.fstat(base))} | _stages(root)
        for name in ("known-hosts", "operations"):
            objects.add(identity(entry(base, name)))
        top = identity(os.fstat(root))
        return Live(top, frozenset(objects), _private_backups(root))
    except OSError as error:
        message = "Cannot identify the live installation; refuse the destination"
        raise StateError(message) from error
