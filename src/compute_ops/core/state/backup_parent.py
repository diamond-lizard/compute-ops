#!/usr/bin/env python3
# Validate the pinned destination parent and the one name published beneath it.
"""Compare path and descriptor identity without imposing modes on the user's parent."""

import os
import stat
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.managed_paths import entry
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

STAGE_PREFIX: Final = ".backup-stage-"


@dataclass(frozen=True, slots=True)
class Parent:
    """A caller-validated destination directory and its open descriptor."""

    path: Path
    fd: int


def verify_parent(parent: Parent) -> None:
    """Reject a renamed or replaced parent; leave its ownership and mode alone."""
    current = parent.path.stat(follow_symlinks=False)
    pinned = os.fstat(parent.fd)
    if not stat.S_ISDIR(current.st_mode) or not os.path.samestat(current, pinned):
        message = f"Backup parent changed during use: {parent.path}"
        raise StateError(message)


def require_absent(parent: int, name: str) -> None:
    """Refuse any existing entry, including dangling links; no-replace does the rest."""
    try:
        entry(parent, name)
    except FileNotFoundError:
        return
    message = f"Backup destination already exists: {name}"
    raise StateError(message)


def require_component(name: str) -> None:
    """Accept one plain name that cannot collide with a private stage."""
    raw = os.fsencode(name)
    if raw in (b"", b".", b"..") or b"/" in raw or b"\x00" in raw:
        message = "Expected one backup name component"
        raise StateError(message)
    if name.casefold().startswith(STAGE_PREFIX):
        message = f"Backup name may not use the reserved {STAGE_PREFIX} prefix"
        raise StateError(message)


def is_empty(fd: int) -> bool:
    """Inspect a pinned directory without following any path."""
    with os.scandir(fd) as children:
        return next(children, None) is None


def named(parent: int, name: str) -> tuple[int, int] | None:
    """Identify a direct child by inode, or report that it is absent."""
    try:
        current = entry(parent, name)
    except FileNotFoundError:
        return None
    return current.st_dev, current.st_ino
