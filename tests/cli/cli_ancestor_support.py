#!/usr/bin/env python3
# Imported by the durable-ancestor tests; not run on its own.
"""Arrange mount edges and unreadable directories for disposable trees."""

import os
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.state.filesystem import native_filesystem

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem


def mounted_at(*inside: Path) -> Filesystem:
    """Report only ``inside`` as one mount; every other directory is elsewhere."""
    native = native_filesystem()
    inodes = {path.stat().st_ino for path in inside}

    def identify(fd: int) -> int:
        outside = os.fstat(fd).st_ino not in inodes
        return native.identify(fd) + outside

    return replace(native, identify=identify)


@contextmanager
def search_only(path: Path) -> Iterator[None]:
    """Let ``path`` be traversed but not read, restoring the owner's access."""
    path.chmod(0o111)
    try:
        yield
    finally:
        path.chmod(0o700)
