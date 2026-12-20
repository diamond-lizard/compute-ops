#!/usr/bin/env python3
# Exercise prepared-receipt recovery with an inaccessible predecessor on disk.
"""Declared protection must be proven before the receipt may advance."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from permission_support import inaccessible
from publication_barrier_support import ReceiptBarrier
from switch_support import pause_after_switch

from compute_ops.core.state.layout_entries import MARKER, RECEIPT, STAGE
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase, Stable, marker
from compute_ops.core.state.publication_restart import DisposalPendingError
from compute_ops.core.state.publication_switch import UncertainPublicationError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("protected", [False, True])
def test_prepared_inventory_failure(tmp_path: Path, *, protected: bool) -> None:
    root = tmp_path / "state"
    first = install(root)
    backup = root / "backups"
    backup.mkdir()
    (backup / "keep").write_bytes(b"protected")
    effects = ReceiptBarrier(root, blocked=False)
    media = replace(effects.storage(), protected=(backup,) if protected else ())
    plan = pause_after_switch(root, first, media, phase=Phase.PREPARED)
    old = root / (STAGE + plan.token)
    pins = old / "known-hosts"
    # Unproven separation keeps the prepared receipt; otherwise it may advance.
    failure = UncertainPublicationError if protected else DisposalPendingError
    receipt = plan if protected else replace(plan, phase=Phase.SWITCHED)
    with (
        inaccessible(pins),
        writer(root) as owner,
        pytest.raises(failure) as caught,
    ):
        finish_publication(owner, media)
    assert isinstance(caught.value.__cause__, PermissionError)
    assert (root / RECEIPT).read_bytes() == receipt.encode()
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (pins / slot_name(1)).read_bytes() == b"first"
    assert (root / "active" / MARKER).read_bytes() == marker(plan.incoming)
    assert (backup / "keep").read_bytes() == b"protected"
    with writer(root) as owner:
        result = finish_publication(owner, media)
        assert result is not None
        assert result.installation_id == plan.incoming
        assert finish_publication(owner, media) == result
    assert not old.exists()
    assert (root / RECEIPT).read_bytes() == Stable(plan.incoming).encode()
    assert effects.moves == [Move.EXCHANGE]
