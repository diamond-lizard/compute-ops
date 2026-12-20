#!/usr/bin/env python3
# Exercise pin file disposal and slot retirement in one writer tenure.
"""Interrupted disposal resumes on reopen; unexpected entries are never removed."""

import os
from typing import TYPE_CHECKING

import pytest
from deletion_support import LIVE
from pin_support import pending_instance, removing_instance, slot_file, slot_state
from state_support import ACCOUNT, SECOND
from sync_support import syncing

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.pin_reserve import reserve_slot
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path

ME = LIVE.identity


@pytest.mark.parametrize("reserved", [True, False])
def test_disposal_removes_the_file_retires_the_slot_and_replays(
    tmp_path: Path, *, reserved: bool
) -> None:
    removing_instance(tmp_path, reserved=reserved)
    assert slot_state(tmp_path) == "removing"
    sync = syncing(slot_file(tmp_path).parent)
    with writer(tmp_path, sync_directory=sync) as owner:
        dispose(owner, ACCOUNT, ME, 20)
        done = local_evidence(tmp_path)
        dispose(owner, ACCOUNT, ME, 20)
        assert local_evidence(tmp_path) == done
    assert slot_state(tmp_path) == "retired"
    assert not slot_file(tmp_path).exists()
    assert sync.seen == 1


def test_crash_between_unlink_and_retire_is_finished_on_reopen(
    tmp_path: Path,
) -> None:
    removing_instance(tmp_path)
    sync = syncing(slot_file(tmp_path).parent, fail=True)
    with (
        writer(tmp_path, sync_directory=sync) as owner,
        pytest.raises(StateError, match="Cannot sync"),
    ):
        dispose(owner, ACCOUNT, ME, 20)
    assert not slot_file(tmp_path).exists()
    assert slot_state(tmp_path) == "removing"
    with writer(tmp_path) as owner:
        dispose(owner, ACCOUNT, ME, 20)
    assert slot_state(tmp_path) == "retired"


@pytest.mark.parametrize("kind", ["link", "directory", "hardlink", "group", "world"])
def test_unexpected_entries_are_refused_and_kept(tmp_path: Path, kind: str) -> None:
    removing_instance(tmp_path, reserved=False)
    entry, outside = slot_file(tmp_path), tmp_path / "outside"
    outside.write_text("keep")
    if kind == "link":
        entry.symlink_to(outside)
    elif kind == "directory":
        entry.mkdir()
    elif kind == "hardlink":
        entry.write_text("key SHA256:first\n")
        entry.chmod(0o600)
        os.link(entry, tmp_path / "alias")
    else:
        entry.write_text("key SHA256:first\n")
        entry.chmod(0o640 if kind == "group" else 0o604)
    with writer(tmp_path) as owner, pytest.raises(StateError):
        dispose(owner, ACCOUNT, ME, 20)
    assert entry.exists() or entry.is_symlink()
    assert outside.read_text() == "keep"
    assert slot_state(tmp_path) == "removing"


def test_active_instance_is_not_disposed(tmp_path: Path) -> None:
    intent = pending_instance(tmp_path)
    with writer(tmp_path) as owner:
        reserve_slot(owner, intent)
        before = local_evidence(tmp_path)
        dispose(owner, ACCOUNT, ME, 20)
        assert local_evidence(tmp_path) == before
    assert slot_file(tmp_path).exists()


def test_foreign_account_cannot_dispose(tmp_path: Path) -> None:
    removing_instance(tmp_path)
    with writer(tmp_path) as owner, pytest.raises(StateError, match="account"):
        dispose(owner, SECOND, ME, 20)
    assert slot_file(tmp_path).exists()
    assert slot_state(tmp_path) == "removing"
