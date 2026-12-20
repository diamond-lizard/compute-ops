#!/usr/bin/env python3
# Preserve pathname dependencies while checking protected publication inputs.
"""Strict resolution alone drops directories traversed before a parent step."""

import stat
from pathlib import Path
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    import os
    from collections.abc import Iterator

_MAX_LINKS: Final = 40


def traversed(location: Path, resolved: Path) -> Iterator[os.stat_result]:
    """Observe the route as supplied, expanding links before the remaining suffix."""
    absolute = location.absolute()
    if absolute == resolved:
        return
    pending = list(reversed(absolute.parts))
    current = Path()
    links = 0
    while pending:
        child = current / pending.pop()
        if resolved.is_relative_to(child):
            # Strict resolution already witnessed this exact canonical prefix.
            current = child
            continue
        info = child.lstat()
        yield info
        if not stat.S_ISLNK(info.st_mode):
            current = child
            continue
        links += 1
        if links > _MAX_LINKS:
            message = "Cannot establish protected input traversal safely"
            raise StateError(message)
        # An absolute target starts with its anchor, resetting the current path.
        pending.extend(reversed(child.readlink().parts))
