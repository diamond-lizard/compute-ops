#!/usr/bin/env python3
# Compare live managed edges without acquiring any additional file handles.
"""A device number alone cannot distinguish a bind mount from its source."""

import os
import sys
from collections.abc import Callable

from compute_ops.core.state.darwin_filesystem import darwin_mount_id
from compute_ops.core.state.linux_filesystem import linux_mount_id
from compute_ops.core.state.schema import StateError

type Identify = Callable[[int, bytes], int]


def native_identity(fd: int, name: bytes, platform: str = sys.platform) -> int:
    """Resolve metadata without requiring rename privileges or opening files."""
    if platform == "linux":
        return linux_mount_id(fd, name)
    if platform == "darwin":
        return darwin_mount_id(fd, name)
    message = f"Cannot verify managed mounts on {platform}"
    raise StateError(message)


def require_mount(
    parent: int,
    name: str,
    device: int,
    *,
    pinned: int | None = None,
    identify: Identify = native_identity,
) -> None:
    """Require a single child on the pinned mount, including after opening."""
    if name in ("", ".", "..") or "/" in name or "\x00" in name:
        message = "Expected one managed path component"
        raise StateError(message)
    if os.fstat(parent).st_dev != device:
        message = "Refusing a filesystem crossing inside managed state"
        raise StateError(message)
    try:
        expected = identify(parent, b"")
        if pinned is not None and identify(pinned, b"") != expected:
            message = f"Pinned state object crosses a mount: {name}"
            raise StateError(message)
    except OSError as error:
        message = "Cannot establish pinned state mount identity"
        raise StateError(message) from error
    if identify(parent, os.fsencode(name)) != expected:
        message = f"Managed state crosses a mount: {name}"
        raise StateError(message)
