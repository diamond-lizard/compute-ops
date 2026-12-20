#!/usr/bin/env python3
# Sync a pinned installation path through an independently durable ancestor.
"""A prior creator may have died after mkdir and before syncing its parent."""

import os
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import directory_identity, entry
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem, Mount
    from compute_ops.core.state.installation_guard import Guard

_FLAGS: Final = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | os.O_NONBLOCK


@dataclass(frozen=True, slots=True)
class Anchor:
    """An independently provisioned durable parent, not a discovered empty root."""

    path: Path
    identity: tuple[int, int]
    mount: Mount


def _chain(
    stack: ExitStack, root: Path, anchor: Anchor, fs: Filesystem
) -> list[tuple[str, int]]:
    if (
        anchor.path not in root.parents
        or anchor.path.resolve(strict=True) != anchor.path
    ):
        message = "Require a durable ancestor outside the state root"
        raise StateError(message)
    fd = stack.enter_context(descriptor(anchor.path, _FLAGS))
    if directory_identity(fd) != anchor.identity:
        message = f"Durable ancestor changed: {anchor.path}"
        raise StateError(message)
    fs.require_mount(fd, anchor.mount)
    chain = [("", fd)]
    for name in root.relative_to(anchor.path).parts:
        _exact_child(fd, name)
        fd = stack.enter_context(descriptor(name, _FLAGS, directory=fd))
        fs.require_mount(fd, anchor.mount)
        chain.append((name, fd))
    return chain


def _exact_child(parent: int, name: str) -> None:
    with os.scandir(parent) as files:
        present = any(item.name == name for item in files)
    if not present:
        message = f"Missing or aliased state directory component: {name}"
        raise StateError(message)


def _verify_chain(chain: list[tuple[str, int]], anchor: Anchor) -> None:
    parent = chain[0][1]
    if not os.path.samestat(anchor.path.stat(follow_symlinks=False), os.fstat(parent)):
        message = "Durability anchor moved during synchronization"
        raise StateError(message)
    for name, child in chain[1:]:
        _require_link(parent, name, child)
        parent = child


def _require_link(parent: int, name: str, child: int) -> None:
    if not os.path.samestat(entry(parent, name), os.fstat(child)):
        message = f"State directory moved during synchronization: {name}"
        raise StateError(message)


def sync_chain(guard: Guard, anchor: Anchor, fs: Filesystem) -> None:
    """Flush every entry bottom-up including reused directories and the anchor."""
    guard.require_exclusive().activity.require_idle()
    try:
        with ExitStack() as stack:
            chain = _chain(stack, guard.root, anchor, fs)
            _sync_pinned(guard, chain, fs)
            _verify_chain(chain, anchor)
    except OSError as error:
        message = f"Cannot synchronize path to {guard.root}: {error.strerror}"
        raise StateError(message) from error


def _sync_pinned(guard: Guard, chain: list[tuple[str, int]], fs: Filesystem) -> None:
    if directory_identity(chain[-1][1]) != guard.identity:
        message = "Refusing to synchronize a different state root"
        raise StateError(message)
    for _, fd in reversed(chain):
        fs.sync_directory(fd)
    guard.directory()
