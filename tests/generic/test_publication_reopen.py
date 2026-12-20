#!/usr/bin/env python3
# Exercise actual read-only WAL reopen failure and recovery with make check.
"""An exchanged pair needs confirmation, not another switch or early disposal."""

import os
import sqlite3
import stat
from contextlib import contextmanager
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_barrier_support import ReceiptBarrier
from switch_support import pause_after_switch

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase, Stable, marker
from compute_ops.core.state.publication_switch import UncertainPublicationError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@contextmanager
def _deny_index_creation(active: Path) -> Iterator[None]:
    """Use the closed, checkpointed incoming tree before its first reopen."""
    assert not (active / f"{DATABASE}-shm").exists()
    original = stat.S_IMODE(active.stat().st_mode)
    active.chmod(0o500)
    try:
        assert not os.access(active, os.W_OK), "Run storage tests unprivileged"
        yield
    finally:
        active.chmod(original)


@pytest.mark.parametrize("phase", list(Phase))
def test_reopen_preserves_pending_evidence(tmp_path: Path, phase: Phase) -> None:
    root = tmp_path / "state"
    first = install(root)
    effects = ReceiptBarrier(root, blocked=False)
    media = effects.storage()
    plan = pause_after_switch(root, first, media, phase=phase)
    active = root / "active"
    old = root / f"stage-{plan.token}"
    with (
        _deny_index_creation(active),
        writer(root) as owner,
        pytest.raises(UncertainPublicationError, match="inspect") as caught,
    ):
        finish_publication(owner, media)
    cause = caught.value.__cause__
    assert isinstance(cause, StateError)
    assert isinstance(cause.__cause__, sqlite3.Error)
    assert (root / RECEIPT).read_bytes() == plan.encode()
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (active / MARKER).read_bytes() == marker(plan.incoming)
    with writer(root) as owner:
        result = finish_publication(owner, media)
    assert result is not None
    assert result.installation_id == plan.incoming
    assert effects.moves == [Move.EXCHANGE]
    assert (root / RECEIPT).read_bytes() == Stable(plan.incoming).encode()
    assert not old.exists()
