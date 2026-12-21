#!/usr/bin/env python3
# Describe an active tree's managed files by metadata alone, never by opening them.
"""An observation of an outgoing installation; by itself it grants nothing."""

import os
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.managed_paths import pin_directory, private_file
from compute_ops.core.state.publication_tree import CHILDREN, validate_entry

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    type Exclude = Callable[[os.stat_result], None]

_VOLATILE: Final = DATABASE + "-shm"


@dataclass(frozen=True, slots=True)
class Entry:
    """One lstat observation; a volatile sidecar keeps only its identity."""

    path: str
    identity: tuple[int, int]
    metadata: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Uninspected:
    """What was seen of a tree whose database was not read, with its inode.

    An observation is not permission: only an explicit acknowledgement of this
    exact value, repeated under the writer, lets a restore replace the tree.
    """

    installation_id: str
    inode: tuple[int, int]
    contents: tuple[Entry, ...]


def _entry(path: str, info: os.stat_result, *, volatile: bool = False) -> Entry:
    identity = (info.st_dev, info.st_ino)
    if volatile:
        return Entry(path, identity, ())
    facts = (
        info.st_mode,
        info.st_uid,
        info.st_gid,
        info.st_nlink,
        info.st_size,
        info.st_mtime_ns,
        info.st_ctime_ns,
    )
    return Entry(path, identity, facts)


def _names(fd: int) -> list[str]:
    with os.scandir(fd) as items:
        return sorted(item.name for item in items)


def _files(
    fd: int, label: str, prefix: str, exclude: Exclude, skip: tuple[str, ...]
) -> list[Entry]:
    found = []
    for name in _names(fd):
        if name in skip:
            continue
        validate_entry(label, name)
        info = private_file(fd, name)
        exclude(info)
        found.append(_entry(prefix + name, info, volatile=name == _VOLATILE))
    return found


def _children(path: Path, fd: int, exclude: Exclude) -> list[Entry]:
    found: list[Entry] = []
    with ExitStack() as stack:
        for child in sorted(set(_names(fd)).intersection(CHILDREN)):
            inner = pin_directory(stack, path / child, fd)
            info = os.fstat(inner)
            exclude(info)
            found.append(_entry(child, info))
            found.extend(_files(inner, child, child + "/", exclude, ()))
    return found


def observe(path: Path, fd: int, exclude: Exclude) -> tuple[Entry, ...]:
    """Record every managed entry of the pinned ``active`` tree by lstat alone.

    Entries are checked as for disposal; a foreign, linked or non-private one
    raises ``StateError``. ``exclude`` sees each entry's metadata.
    """
    found = _files(fd, "active", "", exclude, CHILDREN)
    return tuple(found + _children(path, fd, exclude))
