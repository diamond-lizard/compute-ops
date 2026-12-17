#!/usr/bin/env python3
# Check publication restart holds and abandonment with make pytest.
"""Only a proven first-use abandonment can return to a locks-only root."""

from typing import TYPE_CHECKING

import pytest
from absent_stage_support import prepare_root
from publication_support import storage
from state_support import ACCOUNT

from vast_engine.state.installation_probe import inspect_installation
from vast_engine.state.layout import Status
from vast_engine.state.layout_entries import RECEIPT
from vast_engine.state.locks import writer
from vast_engine.state.publication import ensure_bound, finish_publication
from vast_engine.state.publication_receipt import Stable
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("lost", [True, False])
def test_abandonment_preserves_loss(tmp_path: Path, *, lost: bool) -> None:
    root = tmp_path / "state"
    backup = tmp_path / "source"
    media = storage(tmp_path)
    prior = prepare_root(root, lost=lost)
    with writer(root) as owner:
        assert finish_publication(owner, media) is None
    observed = inspect_installation(root)
    assert not list(root.glob("stage-*"))
    if prior is None:
        assert observed.layout.status is Status.ABSENT
        assert not (root / RECEIPT).exists()
    else:
        assert observed.layout.status is Status.LOST
        assert observed.layout.receipt == Stable(prior.installation_id)
        assert inspect_installation(backup).observed == prior
        with writer(root) as owner, pytest.raises(StateError, match="lost"):
            ensure_bound(owner, media, lambda: ACCOUNT)


def test_missing_stage_with_prepared_receipt_is_not_replayed(tmp_path: Path) -> None:
    root = tmp_path / "state"
    prepare_root(root, lost=False)
    (stage,) = root.glob("stage-*")
    stage.rename(root / "unrelated")
    before = (root / RECEIPT).read_bytes()
    with writer(root) as owner, pytest.raises(StateError, match="Contradictory"):
        finish_publication(owner, storage(tmp_path))
    assert (root / RECEIPT).read_bytes() == before
    assert not (root / "active").exists()
    assert (root / "unrelated").is_dir()
