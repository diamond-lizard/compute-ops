#!/usr/bin/env python3
# Fail the final receipt barrier after abandoning disposable stages.
"""A missing receipt after unlink must not hide an unconfirmed abandonment."""

import errno
from typing import TYPE_CHECKING

import pytest
from absent_stage_support import prepare_root
from publication_barrier_support import ReceiptBarrier

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound, finish_publication
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.publication_switch import UncertainPublicationError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("lost", [False, True])
def test_abandonment_requires_root_sync(tmp_path: Path, *, lost: bool) -> None:
    root = tmp_path / "state"
    prior = prepare_root(root, lost=lost)
    fault = ReceiptBarrier(root)
    media = fault.storage()
    with writer(root) as owner, pytest.raises(UncertainPublicationError) as failed:
        finish_publication(owner, media)
    assert isinstance(failed.value.__cause__, OSError)
    assert failed.value.__cause__.errno == errno.EIO
    before = inspect_installation(root).layout
    assert before.stage is None
    assert before.active is None
    assert before.status is (Status.LOST if lost else Status.ABSENT)
    with writer(root) as owner, pytest.raises(UncertainPublicationError, match="sync"):
        finish_publication(owner, media)
    fault.blocked = False
    if prior is None:
        with writer(root) as owner:
            assert finish_publication(owner, media) is None
        assert "absent" in fault.confirmed
    else:
        with writer(root) as owner, pytest.raises(StateError, match="Lost"):
            finish_publication(owner, media)
        assert "stable" in fault.confirmed
        assert before.receipt == Stable(prior.installation_id)
        with writer(root) as owner, pytest.raises(StateError, match="lost"):
            ensure_bound(owner, media, lambda: pytest.fail("unexpected first use"))
    assert inspect_installation(root).layout == before
    assert not fault.moves
