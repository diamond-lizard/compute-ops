#!/usr/bin/env python3
# Check ambiguous residue and pre-publication loss recovery with make pytest.
"""Never erase the last evidence of prior management after interruption."""

import multiprocessing
import signal
from typing import TYPE_CHECKING

import pytest
from absent_stage_support import prepare_root
from installation_support import install
from publication_process import kill_writer
from publication_support import storage

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.layout_entries import RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def test_crash_after_seal_before_receipt_switch(tmp_path: Path) -> None:
    root = tmp_path / "state"
    kill_writer(root, "sealed", None)
    assert not (root / "active").exists()
    with pytest.raises(StateError, match="Interrupted publication receipt"):
        inspect_installation(root)
    assert list(root.glob("publication-tmp-*"))
    assert not (root / RECEIPT).exists()


def test_empty_unmarked_residue_must_not_be_removed(tmp_path: Path) -> None:
    root = tmp_path / "state"
    kill_writer(root, "marker-removed", install(root))
    before = (root / RECEIPT).read_bytes()
    with writer(root) as owner, pytest.raises(StateError, match="Unrecognised"):
        finish_publication(owner, storage(tmp_path))
    (remaining,) = root.glob("stage-*")
    assert not list(remaining.iterdir())
    assert (root / RECEIPT).read_bytes() == before


def _abandon(root: Path, pipe: Connection) -> None:
    prior = prepare_root(root, lost=True)
    assert prior is not None
    pipe.send_bytes(prior.installation_id.encode())
    assert pipe.poll(30)


def test_killed_restore_preserves_prior_loss(tmp_path: Path) -> None:
    root = tmp_path / "state"
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_abandon, args=(root, child))
    process.start()
    child.close()
    try:
        assert parent.poll(30)
        old = parent.recv_bytes().decode()
    finally:
        if process.is_alive():
            process.kill()
        parent.close()
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
        process.close()
    with writer(root) as owner:
        assert finish_publication(owner, storage(tmp_path)) is None
    result = inspect_installation(root)
    assert result.layout.status is Status.LOST
    assert result.layout.receipt == Stable(old)
