#!/usr/bin/env python3
# Exercise confirmed publication with a real inaccessible predecessor on disk.
"""An unrelated protected backup cannot change the outcome of failed cleanup."""

import os
import stat
from contextlib import contextmanager
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_barrier_support import ReceiptBarrier
from switch_support import pause_after_switch

from vast_engine.state.layout_entries import MARKER, RECEIPT, STAGE
from vast_engine.state.locks import writer
from vast_engine.state.native_rename import Move
from vast_engine.state.pin_slots import slot_name
from vast_engine.state.publication import finish_publication
from vast_engine.state.publication_receipt import Phase, Stable, marker
from vast_engine.state.publication_restart import DisposalPendingError
from vast_engine.state.publication_switch import UncertainPublicationError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@contextmanager
def _inaccessible(directory: Path) -> Iterator[None]:
    original = stat.S_IMODE(directory.stat().st_mode)
    directory.chmod(0)
    try:
        assert not os.access(directory, os.R_OK, effective_ids=True), "Run unprivileged"
        yield
    finally:
        directory.chmod(original)


@pytest.mark.parametrize("protected", [False, True])
def test_failed_inventory_is_pending(tmp_path: Path, *, protected: bool) -> None:
    root = tmp_path / "state"
    first = install(root)
    backup = root / "backups"
    backup.mkdir()
    (backup / "keep").write_bytes(b"protected")
    effects = ReceiptBarrier(root, blocked=False)
    media = replace(effects.storage(), protected=(backup,) if protected else ())
    plan = pause_after_switch(root, first, media)
    old = root / (STAGE + plan.token)
    pins = old / "known-hosts"
    active = (root / "active").stat().st_ino
    with (
        _inaccessible(pins),
        writer(root) as owner,
        pytest.raises(DisposalPendingError) as caught,
    ):
        finish_publication(owner, media)
    assert isinstance(caught.value.__cause__, PermissionError)
    assert (backup / "keep").read_bytes() == b"protected"
    assert str(old) in str(caught.value)
    assert (root / RECEIPT).read_bytes() == plan.encode()
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (pins / slot_name(1)).read_bytes() == b"first"
    assert (old / "operations").is_dir()
    assert (root / "active" / MARKER).read_bytes() == marker(plan.incoming)
    with writer(root) as owner:
        result = finish_publication(owner, media)
        assert result is not None
        assert result.installation_id == plan.incoming
        assert finish_publication(owner, media) == result
    assert not old.exists()
    assert (root / RECEIPT).read_bytes() == Stable(plan.incoming).encode()
    assert (root / "active").stat().st_ino == active
    assert (backup / "keep").read_bytes() == b"protected"
    assert effects.moves == [Move.EXCHANGE]


@pytest.mark.parametrize("phase", list(Phase))
def test_conflicting_predecessor_is_uncertain(tmp_path: Path, phase: Phase) -> None:
    root = tmp_path / "state"
    first = install(root)
    effects = ReceiptBarrier(root, blocked=False)
    media = effects.storage()
    plan = pause_after_switch(root, first, media, phase=phase)
    old = root / (STAGE + plan.token)
    (old / MARKER).write_bytes(marker(plan.incoming))
    with writer(root) as owner, pytest.raises(UncertainPublicationError):
        finish_publication(owner, media)
    assert (root / RECEIPT).read_bytes() == plan.encode()
    assert (old / MARKER).read_bytes() == marker(plan.incoming)
    assert (old / "known-hosts" / slot_name(1)).read_bytes() == b"first"
    assert effects.moves == [Move.EXCHANGE]
