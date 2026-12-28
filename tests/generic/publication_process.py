#!/usr/bin/env python3
# Terminate isolated real publication attempts at a proven barrier with make pytest.
"""Only a confirmed barrier followed by SIGKILL is an interruption test."""

import multiprocessing
import signal
from typing import TYPE_CHECKING

import pytest
from publication_crash_support import run

from compute_ops.core.state.locks import WriterBusyError, writer

if TYPE_CHECKING:
    from collections.abc import Callable
    from multiprocessing.connection import Connection
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry
    from compute_ops.core.state.transactions import Stamp


def kill_writer(
    root: Path, phase: str, prior: Stamp | tuple[BlacklistEntry, ...] | None
) -> None:
    """Verify writer exclusion before terminating the paused publisher."""
    kill_child(run, root, phase, prior)


def kill_child[T](
    target: Callable[[Path, str, T, Connection], None],
    root: Path,
    phase: str,
    detail: T,
) -> None:
    """Require the named pause and a held writer before terminating the child."""
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=target, args=(root, phase, detail, child))
    process.start()
    child.close()
    try:
        assert parent.poll(30)
        assert parent.recv_bytes() == phase.encode()
        with pytest.raises(WriterBusyError), writer(root):
            pytest.fail("second writer acquired during publication")
    finally:
        if process.is_alive():
            process.kill()
        parent.close()
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
        process.close()
