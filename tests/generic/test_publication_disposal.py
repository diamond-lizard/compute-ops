#!/usr/bin/env python3
# Exercise guarded disposal with genuine old and new directories via make pytest.
"""The marker is the final proof of ownership; an unrelated inode never qualifies."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_support import publish_copy, storage
from switch_support import pause_after_switch

from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase, Stable
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def test_real_exchange_preserves_pins_and_backups(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    before = local_evidence(root, (1,))
    backup = root / "backups"
    backup.mkdir()
    (backup / "keep").write_bytes(b"protected")
    media = replace(storage(tmp_path), protected=(backup,))
    result = publish_copy(root, first, media)
    assert first.installation_id != result.installation_id
    assert result.revision == 1
    assert inspect_installation(root).recovery is not None
    assert local_evidence(root, (1,)).pins == before.pins
    assert (backup / "keep").read_bytes() == b"protected"
    assert not list(root.glob("stage-*"))
    with writer(root) as owner:
        assert finish_publication(owner, media) == result
    assert inspect_installation(root).layout.receipt == Stable(result.installation_id)


@pytest.mark.parametrize("problem", ["extra", "linked", "protected"])
def test_unsafe_old_tree_cannot_be_disposed(tmp_path: Path, problem: str) -> None:
    root = tmp_path / "state"
    first = install(root)
    active = root / "active"
    media = storage(tmp_path)
    if problem == "extra":
        (active / "unexpected").touch(mode=0o600)
    elif problem == "linked":
        (active / "known-hosts" / "0000000000000002").symlink_to(root / RECEIPT)
    else:
        alias = tmp_path / "input"
        alias.symlink_to(active, target_is_directory=True)
        media = replace(media, protected=(alias,))
    with pytest.raises(StateError, match=r"Unexpected|private|Protected"):
        publish_copy(root, first, media)
    assert inspect_installation(root).observed == first
    assert not list(root.glob("stage-*"))


def test_unmarked_partial_disposal_never_removes_leftovers(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    media = storage(tmp_path)
    pending = pause_after_switch(root, first, media)
    assert pending.phase is Phase.SWITCHED
    stage = root / f"stage-{pending.token}"
    (stage / MARKER).unlink()
    with writer(root) as owner, pytest.raises(StateError, match="Unrecognised"):
        finish_publication(owner, media)
    assert stage.exists()
    assert inspect_installation(root).layout.status is Status.INTERRUPTED
