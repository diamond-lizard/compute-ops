#!/usr/bin/env python3
# Match a restore root to a qualified durable anchor without changing anything.
"""Read-only: open only existing components, never follow or create a link."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.filesystem_sync import Anchor
    from compute_ops.core.state.publication_context import Storage

_FLAGS: Final = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | os.O_NONBLOCK


def _walk(
    stack: ExitStack, fd: int, parts: tuple[str, ...], anchor: Anchor, media: Storage
) -> None:
    for name in parts:
        try:
            fd = stack.enter_context(descriptor(name, _FLAGS, directory=fd))
        except FileNotFoundError:
            return
        media.fs.require_mount(fd, anchor.mount)


def _verified(target: Path, anchor: Anchor, media: Storage) -> None:
    with ExitStack() as stack:
        fd = stack.enter_context(descriptor(anchor.path, _FLAGS))
        if directory_identity(fd) != anchor.identity:
            message = f"Durable ancestor changed: {anchor.path}"
            raise StateError(message)
        media.fs.require_mount(fd, anchor.mount)
        parts = target.relative_to(anchor.path).parts
        _walk(stack, fd, parts, anchor, media)


def _usable(target: Path, storage: Storage) -> Anchor | None:
    for anchor in storage.anchors:
        if (
            anchor.path in target.parents
            and anchor.path.resolve(strict=True) == anchor.path
        ):
            return anchor
    return None


def require_anchored(root: Path, storage: Storage) -> None:
    """Match the root to a qualified anchor by path, inode and mount, read-only.

    Works for an absent root, an existing guard-less root and a guarded one:
    only the components that already exist are opened, without following links.
    """
    target = root.resolve()
    try:
        anchor = _usable(target, storage)
        if anchor is not None:
            _verified(target, anchor, storage)
            return
    except OSError as error:
        message = f"Cannot verify the durable path to {target}: {error.strerror}"
        raise StateError(message) from error
    message = f"No qualified durable local filesystem for {target}"
    raise StateError(message)
