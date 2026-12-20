#!/usr/bin/env python3
# Kill a real publication child before and after sync and exchange with make pytest.
"""An early child exit is never accepted as proof of a crash boundary."""

from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_process import kill_writer
from publication_support import storage

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("phase", ["reserving", "reserved", "committing", "committed"])
def test_unpublished_stages_are_never_promoted(tmp_path: Path, phase: str) -> None:
    root = tmp_path / "state"
    kill_writer(root, phase, None)
    found = inspect_installation(root)
    assert not (root / "active").exists()
    if phase == "reserving":
        assert found.layout.status is Status.ABSENT
    else:
        assert found.layout.status is Status.INTERRUPTED
        with writer(root) as owner, pytest.raises(StateError, match="preserve"):
            finish_publication(owner, storage(tmp_path))
        assert found.layout == inspect_installation(root).layout


@pytest.mark.parametrize("prior", [False, True])
@pytest.mark.parametrize(
    "phase", ["prepared", "renamed", "synced", "switched", "stable-visible", "stable"]
)
def test_no_double_switch(tmp_path: Path, phase: str, *, prior: bool) -> None:
    root = tmp_path / "state"
    original = install(root) if prior else None
    kill_writer(root, phase, original)
    layout = inspect_installation(root).layout
    media = storage(tmp_path)
    with writer(root) as owner:
        finished = finish_publication(owner, media)
        repeated = finish_publication(owner, media)
    result = inspect_installation(root)
    if phase == "prepared":
        assert finished is None
        assert repeated == original
    else:
        assert finished is not None
        assert finished != original
        assert repeated == finished
        assert finished.installation_id == layout.active
        assert (result.recovery is not None) is prior
    assert result.observed == repeated
    assert not list(root.glob("stage-*"))


def test_partial_disposal_keeps_the_incoming_tree(tmp_path: Path) -> None:
    root = tmp_path / "state"
    kill_writer(root, "removing-marker", install(root))
    incoming = inspect_installation(root).layout.active
    with writer(root) as owner:
        finished = finish_publication(owner, storage(tmp_path))
    assert finished is not None
    assert finished.installation_id == incoming
    assert not list(root.glob("stage-*"))
