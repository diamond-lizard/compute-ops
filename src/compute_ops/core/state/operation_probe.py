#!/usr/bin/env python3
# Observe one current operation under a shared installation guard.
"""Only contention at the nonblocking shared flock proves exclusive ownership."""

import errno
import fcntl
from collections.abc import Callable
from contextlib import ExitStack
from enum import Enum, auto

from compute_ops.core.state.installation import Installation
from compute_ops.core.state.managed_paths import (
    open_existing,
    pin_directory,
    verify_file,
)
from compute_ops.core.state.operation_ids import lock_name
from compute_ops.core.state.schema import StateError


class Liveness(Enum):
    """Evidence at inspection time, independent of the global writer."""

    ACTIVE = auto()
    INACTIVE = auto()
    TERMINAL = auto()
    UNKNOWN = auto()


type Opener = Callable[[ExitStack, int, str], int]
type LockProbe = Callable[[Installation, str], Liveness]


def _shared(fd: int) -> Liveness:
    """Distinguish a busy lock from an unavailable locking facility."""
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError as error:
        if error.errno not in (errno.EAGAIN, errno.EWOULDBLOCK):
            raise
        return Liveness.ACTIVE
    return Liveness.INACTIVE


def probe(
    tree: Installation,
    op_id: str,
    *,
    opener: Opener = open_existing,
) -> Liveness:
    """Open an existing object independently and close it before the next read."""
    try:
        name = lock_name(op_id)
        path = tree.path.parent / "operations"
        with ExitStack() as stack:
            directory = pin_directory(stack, path, tree.directory())
            fd = opener(stack, directory, name)
            result = _shared(fd)
            verify_file(directory, name, fd)
            return result
    except OSError, StateError:
        return Liveness.UNKNOWN
