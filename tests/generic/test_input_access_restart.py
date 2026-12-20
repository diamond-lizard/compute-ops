#!/usr/bin/env python3
# Exercise effective permissions on disposable inputs with make check-persistent.
"""Refuse inaccessible inputs before creation, switching or predecessor removal."""

import os
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_barrier_support import ReceiptBarrier
from switch_support import pause_after_switch

from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase, marker
from compute_ops.core.state.publication_switch import UncertainPublicationError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("phase", list(Phase))
def test_revoked_before_disposal(tmp_path: Path, phase: Phase) -> None:
    root = tmp_path / "state"
    first = install(root)
    backup = tmp_path / "backup"
    backup.mkdir(mode=0o700)
    effects = ReceiptBarrier(root, blocked=False)
    media = replace(effects.storage(), protected=(backup,))
    plan = pause_after_switch(root, first, media, phase=phase)
    old = root / f"stage-{plan.token}"
    backup.chmod(0o400)
    try:
        assert not os.access(backup, os.X_OK, effective_ids=True), "Run unprivileged"
        with writer(root) as owner, pytest.raises(UncertainPublicationError) as failure:
            finish_publication(owner, media)
        assert "input access" in str(failure.value)
    finally:
        backup.chmod(0o700)
    assert (root / RECEIPT).read_bytes() == plan.encode()
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (root / "active" / MARKER).read_bytes() == marker(plan.incoming)
    with writer(root) as owner:
        result = finish_publication(owner, media)
    assert result is not None
    assert result.installation_id == plan.incoming
    assert effects.moves == [Move.EXCHANGE]
    assert not old.exists()
