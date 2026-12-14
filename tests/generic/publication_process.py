#!/usr/bin/env python3
# Terminate isolated real publication attempts at a proven barrier with make pytest.
"""Only a confirmed barrier followed by SIGKILL is an interruption test."""

import multiprocessing
import signal
from pathlib import Path

import pytest
from publication_crash_support import run

from vast_engine.state.locks import WriterBusyError, writer
from vast_engine.state.transactions import Stamp


def kill_writer(root: Path, phase: str, prior: Stamp | None) -> None:
    """Verify writer exclusion before terminating the paused publisher."""
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=run, args=(root, phase, prior, child))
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
