#!/usr/bin/env python3
# Exercise final receipt failures and recovery via make check.
"""A visible stable receipt alone must not license completion or mutation."""

import errno
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_barrier_support import ReceiptBarrier
from publication_support import publish_copy, storage
from state_support import ACCOUNT

from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication import ensure_bound, finish_publication
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.publication_switch import UncertainPublicationError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp


def _publish(fault: ReceiptBarrier, prior: Stamp | None) -> None:
    """Reach the real final barrier through first use or replacement."""
    media = fault.storage()
    if prior is None:
        with writer(fault.root, create=True) as owner:
            ensure_bound(owner, media, lambda: ACCOUNT)
    else:
        publish_copy(fault.root, prior, media)


@pytest.mark.parametrize("exchange", [False, True])
def test_visible_receipt_requires_sync(tmp_path: Path, *, exchange: bool) -> None:
    root = tmp_path / "state"
    fault = ReceiptBarrier(root)
    media = fault.storage()
    prior = install(root) if exchange else None
    with pytest.raises(UncertainPublicationError) as failed:
        _publish(fault, prior)
    assert isinstance(failed.value.__cause__, OSError)
    assert failed.value.__cause__.errno == errno.EIO
    observed = inspect_installation(root)
    current = observed.observed
    assert current is not None
    assert current != prior
    assert observed.layout.receipt == Stable(current.installation_id)
    assert not list(root.glob("stage-*"))
    receipt = (root / RECEIPT).stat()
    active = (root / "active").stat()
    with writer(root) as owner, pytest.raises(UncertainPublicationError, match="sync"):
        finish_publication(owner, media)
    with (
        writer(root, sync_directory=fault.sync) as owner,
        pytest.raises(StateError, match="sync publication"),
        installation(root, owner),
    ):
        pytest.fail("issued a writable grant before the root barrier")
    assert inspect_installation(root) == observed
    fault.blocked = False
    with writer(root) as owner:
        assert finish_publication(owner, media) == current
        assert "stable" in fault.confirmed
        assert finish_publication(owner, media) == current
    assert (root / RECEIPT).stat().st_ino == receipt.st_ino
    assert (root / "active").stat().st_ino == active.st_ino
    assert fault.moves == [Move.EXCHANGE if exchange else Move.EXCLUSIVE]


def test_stable_recovery_requires_a_qualified_root(tmp_path: Path) -> None:
    root = tmp_path / "state"
    original = install(root)
    unqualified = replace(storage(tmp_path), anchors=())
    with writer(root) as owner, pytest.raises(StateError, match="No qualified"):
        finish_publication(owner, unqualified)
    assert inspect_installation(root).observed == original


def test_retained_writer_cannot_bypass_publication_failure(tmp_path: Path) -> None:
    root = tmp_path / "state"
    fault = ReceiptBarrier(root)
    with writer(root, create=True, sync_directory=fault.sync) as owner:
        with pytest.raises(UncertainPublicationError):
            ensure_bound(owner, fault.storage(), lambda: ACCOUNT)
        with pytest.raises(StateError, match="sync"), installation(root, owner):
            pytest.fail("retained writer bypassed a failed receipt barrier")
        fault.blocked = False
        with installation(root, owner) as active:
            assert "stable" in fault.confirmed
            assert active.installation_id is not None
