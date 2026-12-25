#!/usr/bin/env python3
# Observe WAL sidecars and hold frames under an open mask with make pytest.
"""Change the mask only in the disposable child that creates the sidecars."""

import multiprocessing
import os
import signal
import stat
from contextlib import contextmanager
from typing import TYPE_CHECKING

from wal_process import hold
from wal_support import expect, fresh, sidecar

from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    from collections.abc import Iterator
    from multiprocessing.connection import Connection
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp


def _hold_unmasked(root: Path, first: Stamp, channel: Connection) -> None:
    os.umask(0)
    hold(root, first, channel, crash=True)


@contextmanager
def unmasked_pending(root: Path) -> Iterator[Stamp]:
    """Yield while the child keeps a committed frame, then kill it."""
    first = fresh(root)
    # Closing a writer removes the sidecars, so the child must create them itself
    # for its mask to matter.
    with (
        writer(root) as owner,
        installation(root, owner) as tree,
        connection(tree.path, tree),
    ):
        pass
    assert not sidecar(root, "-wal").exists()
    assert not sidecar(root, "-shm").exists()
    ctx = multiprocessing.get_context("spawn")
    parent, worker = ctx.Pipe()
    process = ctx.Process(target=_hold_unmasked, args=(root, first, worker))
    process.start()
    worker.close()
    try:
        expect(parent, b"committed")
        yield first
        process.kill()
        process.join(timeout=20)
        assert process.exitcode == -signal.SIGKILL
    finally:
        parent.close()
        if process.is_alive():
            process.kill()
            process.join(timeout=10)
        process.close()


def files(root: Path) -> dict[str, tuple[int, int, int]]:
    """Identify every active file without opening any SQLite inode."""
    found = {path.name: path.lstat() for path in (root / "active").iterdir()}
    return {
        name: (info.st_dev, info.st_ino, info.st_size)
        for name, info in found.items()
        if stat.S_ISREG(info.st_mode)
    }
