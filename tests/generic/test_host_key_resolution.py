#!/usr/bin/env python3
# Resolve an interrupted host-key replacement from exact local evidence only.
"""Only the verified old or new key settles it; no new replacement is opened."""

from typing import TYPE_CHECKING

import pytest
from host_key_approval import Approval
from host_key_interrupt import interrupt, sibling
from host_key_scene import NEW, OLD, line, scene
from host_key_state import frozen, refused, trusts
from pin_support import slot_file
from retrieval_support import INSTANCE_ANSWER

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.host_key_replacement import replace_host_key
from compute_ops.providers.vast.host_key_resolution import resolve_host_key_replacement

if TYPE_CHECKING:
    from pathlib import Path

    from host_key_scene import Scene


def pending(this: Scene) -> bool:
    """Whether an intent is still stored for the pinned slot."""
    with installation(this.root) as tree, snapshot(tree) as db:
        return pending_pin(db, this.target.slot) is not None


def test_the_old_key_in_place_cancels_and_removes_only_the_sibling(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path, replies=(INSTANCE_ANSWER,) * 6)
    interrupt(this)
    refused(this, match="not current")
    seen = resolve_host_key_replacement(this.access, this.held.identity)
    assert seen == PinFile(this.target, OLD)
    assert not pending(this)
    assert not sibling(this).exists()
    assert trusts(this, OLD)
    replace_host_key(this.access, this.request(), Approval().confirmation())
    assert trusts(this, NEW)


def test_the_new_key_in_place_is_recorded_as_trusted(tmp_path: Path) -> None:
    this = scene(tmp_path)
    interrupt(this, after_swap=True)
    seen = resolve_host_key_replacement(this.access, this.held.identity)
    assert seen == PinFile(this.target, NEW)
    assert not pending(this)
    assert trusts(this, NEW)
    assert not trusts(this, OLD)


def test_any_other_key_is_refused_and_everything_is_kept(tmp_path: Path) -> None:
    this = scene(tmp_path)
    interrupt(this)
    slot_file(this.root).write_bytes(line("third"))
    before = frozen(this)
    with pytest.raises(StateError, match="neither"):
        resolve_host_key_replacement(this.access, this.held.identity)
    assert frozen(this) == before
    assert sibling(this).exists()


def test_nothing_pending_means_nothing_to_resolve(tmp_path: Path) -> None:
    this = scene(tmp_path)
    before = frozen(this)
    with pytest.raises(StateError, match="No interrupted"):
        resolve_host_key_replacement(this.access, this.held.identity)
    assert frozen(this) == before


def test_an_unowned_sibling_refuses_before_creating_intent(tmp_path: Path) -> None:
    this = scene(tmp_path)
    sibling(this).touch(mode=0o600)
    refused(this, match="sibling already exists")
    assert sibling(this).read_bytes() == b""
    assert not pending(this)
