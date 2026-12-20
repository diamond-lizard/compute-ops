#!/usr/bin/env python3
# Test protected predecessor and unpublished stage recovery with make check.
"""Recovery cannot remove a protected entry through an alternative path."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from absent_stage_support import prepare_root
from installation_support import install
from protected_support import alternate
from publication_support import storage
from switch_support import pause_after_switch

from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase, marker
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("phase", list(Phase))
@pytest.mark.parametrize("relative", [".", "known-hosts/0000000000000001"])
def test_resumption_preserves_the_entire_predecessor(
    tmp_path: Path, phase: Phase, relative: str
) -> None:
    root = tmp_path / "state"
    first = install(root)
    plan = pause_after_switch(root, first, storage(tmp_path), phase=phase)
    old = root / f"stage-{plan.token}"
    media = alternate(tmp_path, old / relative)
    with writer(root) as owner, pytest.raises(StateError, match="Protected input"):
        finish_publication(owner, media)
    assert (root / RECEIPT).read_bytes() == plan.encode()
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (old / "known-hosts/0000000000000001").read_bytes() == b"first"
    assert (old / "operations").is_dir()
    assert (root / "active" / MARKER).read_bytes() == marker(plan.incoming)


def test_alias_of_a_protected_ancestor_blocks_partial_cleanup(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    plan = pause_after_switch(root, first, storage(tmp_path))
    old = root / f"stage-{plan.token}"
    (old / "operations").rmdir()
    media = alternate(tmp_path, old / "known-hosts", nested=True)
    with writer(root) as owner, pytest.raises(StateError, match="Protected input"):
        finish_publication(owner, media)
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (old / "known-hosts/0000000000000001").read_bytes() == b"first"
    assert (root / RECEIPT).read_bytes() == plan.encode()


def test_unpublished_stage_is_not_abandoned_over_input(tmp_path: Path) -> None:
    root = tmp_path / "state"
    prepare_root(root, lost=False)
    (stage,) = root.glob("stage-*")
    before = (root / RECEIPT).read_bytes()
    media = alternate(tmp_path, stage / "state.sqlite3")
    with writer(root) as owner, pytest.raises(StateError, match="Protected input"):
        finish_publication(owner, media)
    assert (root / RECEIPT).read_bytes() == before
    assert (stage / "state.sqlite3").is_file()
    assert not (root / "active").exists()


def test_missing_input_cannot_be_assumed_separate(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    plan = pause_after_switch(root, first, storage(tmp_path))
    media = replace(storage(tmp_path), protected=(tmp_path / "missing",))
    with writer(root) as owner, pytest.raises(StateError, match="verify protected"):
        finish_publication(owner, media)
    old = root / f"stage-{plan.token}"
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (root / RECEIPT).read_bytes() == plan.encode()
