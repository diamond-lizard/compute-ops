#!/usr/bin/env python3
# Check destination space against the live snapshot and known-hosts inventory.
"""An early conservative estimate; the actual writes still must handle ENOSPC."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.pin_paths import entry_names, pinned_hosts
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.pin_paths import Hosts


def free_bytes(directory: int) -> int:
    """Return bytes available to the calling user on the pinned destination."""
    fs = os.fstatvfs(directory)
    return fs.f_bavail * fs.f_frsize


def _size(hosts: Hosts, name: str) -> int:
    item = hosts.lookup(name)
    if item is None:
        message = "Known-hosts inventory changed during backup sizing"
        raise StateError(message)
    return item.st_size


def _pin_bytes(tree: Installation) -> int:
    with pinned_hosts(tree) as hosts:
        return sum(_size(hosts, name) for name in entry_names(hosts))


def require_space(
    db: sqlite3.Connection,
    tree: Installation,
    directory: int,
    available: Callable[[int], int],
) -> None:
    """Allow room for the database and its temporary WAL, pins and metadata."""
    pages = int(db.execute("PRAGMA page_count").fetchone()[0])
    page_size = int(db.execute("PRAGMA page_size").fetchone()[0])
    needed = 2 * pages * page_size + _pin_bytes(tree) + page_size
    if available(directory) < needed:
        message = "Insufficient space for a verified state backup"
        raise StateError(message)
