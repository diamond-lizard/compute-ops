#!/usr/bin/env python3
# Hold the installation guard exclusively only for the final pin file swap.
"""Staging and settlement take the shared guard; the rename takes it alone."""

from typing import TYPE_CHECKING

import pytest
from host_key_scene import NEW, line, scene
from host_sync_support import HostSync
from pin_replace_support import NEW_BYTES, begin, settled_pin
from pin_support import fingerprints, slot_file

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_preview import Replacement, preview_replacement
from compute_ops.core.state.pin_replace_files import stage_replacement
from compute_ops.core.state.pin_replacing import replace_key
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_only_the_rename_and_its_directory_sync_hold_the_guard_exclusively(
    tmp_path: Path,
) -> None:
    settled_pin(tmp_path)
    sync = HostSync(tmp_path)
    with writer(tmp_path, sync_directory=sync) as owner:
        pending = begin(owner)
        stage_replacement(owner, pending, NEW_BYTES, fingerprints)
    assert sync.events == ["file", "dir", "dir"]
    assert sync.exclusive == [False, False, True]
    assert slot_file(tmp_path).read_bytes() == NEW_BYTES


def test_a_whole_replacement_holds_the_guard_exclusively_once_and_never_at_rest(
    tmp_path: Path,
) -> None:
    this = scene(tmp_path)
    access = this.access
    preview = preview_replacement(
        this.root, this.account, this.held.identity, this.target.endpoint, access.reader
    )
    sync = HostSync(this.root)
    with writer(this.root, sync_directory=sync) as owner:
        replace_key(
            owner,
            this.account,
            Replacement(preview, NEW, line("second")),
            access.reader,
            access.clock,
        )
        assert not sync.exclusive_held()
    assert sync.events == ["file", "dir", "dir", "file", "dir"]
    assert sync.exclusive == [False, False, True, False, False]
    assert not sync.exclusive_held()


def test_a_failed_swap_sync_leaves_the_guard_released(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    sync = HostSync(tmp_path, fail_at=3)
    with writer(tmp_path, sync_directory=sync) as owner:
        pending = begin(owner)
        with pytest.raises(StateError, match="known-hosts directory"):
            stage_replacement(owner, pending, NEW_BYTES, fingerprints)
        assert not sync.exclusive_held()
