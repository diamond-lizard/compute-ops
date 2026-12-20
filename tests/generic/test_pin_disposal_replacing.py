#!/usr/bin/env python3
# Dispose of an instance whose key replacement was interrupted before its removal.
"""The slot's own replacement sibling goes with its pin file; no other entry does."""

from typing import TYPE_CHECKING

import pytest
from pin_replace_support import recorded, sibling
from pin_support import slot_file, slot_state
from replacing_support import ME, backup_names, interrupted
from state_support import ACCOUNT
from sync_support import syncing

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_removal_during_a_replacement_leaves_the_pending_write_to_disposal(
    tmp_path: Path,
) -> None:
    interrupted(tmp_path)
    assert sibling(tmp_path).exists()
    with writer(tmp_path) as owner:
        assert recorded(owner) == (None, None)
    with pytest.raises(StateError, match="Unexpected known-hosts entry"):
        backup_names(tmp_path)


def test_disposal_removes_the_sibling_with_the_file_and_backup_passes_again(
    tmp_path: Path,
) -> None:
    interrupted(tmp_path)
    sync = syncing(slot_file(tmp_path).parent)
    with writer(tmp_path, sync_directory=sync) as owner:
        dispose(owner, ACCOUNT, ME, 20)
        dispose(owner, ACCOUNT, ME, 20)
    assert slot_state(tmp_path) == "retired"
    assert not slot_file(tmp_path).exists()
    assert not sibling(tmp_path).exists()
    assert sync.seen == 1
    assert backup_names(tmp_path) == []


def test_an_interrupted_disposal_with_a_sibling_is_repeated_to_completion(
    tmp_path: Path,
) -> None:
    interrupted(tmp_path)
    sync = syncing(slot_file(tmp_path).parent, fail=True)
    with (
        writer(tmp_path, sync_directory=sync) as owner,
        pytest.raises(StateError, match="Cannot sync"),
    ):
        dispose(owner, ACCOUNT, ME, 20)
    assert not sibling(tmp_path).exists()
    assert slot_state(tmp_path) == "removing"
    with writer(tmp_path) as owner:
        dispose(owner, ACCOUNT, ME, 20)
    assert slot_state(tmp_path) == "retired"
    assert backup_names(tmp_path) == []


def test_disposal_removes_a_sibling_alone_when_the_file_is_already_gone(
    tmp_path: Path,
) -> None:
    interrupted(tmp_path)
    slot_file(tmp_path).unlink()
    with writer(tmp_path) as owner:
        dispose(owner, ACCOUNT, ME, 20)
    assert slot_state(tmp_path) == "retired"
    assert not sibling(tmp_path).exists()
