#!/usr/bin/env python3
# Spare every entry that is not the removed slot's own, and refuse unsafe siblings.
"""Disposal removes only the slot's file and sibling, and only if both are private."""

from typing import TYPE_CHECKING

import pytest
from pin_replace_support import NEW_BYTES, sibling
from pin_support import slot_file, slot_state
from replacing_support import ME, interrupted, private
from state_support import ACCOUNT

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_only_the_removed_slots_own_entries_are_removed(tmp_path: Path) -> None:
    interrupted(tmp_path)
    other = slot_file(tmp_path, 2)
    neighbours = {
        other: b"other slot",
        other.with_name(other.name + ".replace"): b"other sibling",
        other.with_name("notes"): b"unrelated",
        slot_file(tmp_path).with_name(slot_file(tmp_path).name + ".old"): b"stray",
    }
    for path, content in neighbours.items():
        private(path, content)
    with writer(tmp_path) as owner:
        dispose(owner, ACCOUNT, ME, 20)
    assert slot_state(tmp_path) == "retired"
    for path, content in neighbours.items():
        assert path.read_bytes() == content


@pytest.mark.parametrize("kind", ["link", "directory", "group", "hardlink"])
def test_an_unsafe_sibling_is_refused_and_kept_with_the_slot_file(
    tmp_path: Path, kind: str
) -> None:
    interrupted(tmp_path)
    entry, outside = sibling(tmp_path), tmp_path / "outside"
    entry.unlink()
    outside.write_text("keep")
    if kind == "link":
        entry.symlink_to(outside)
    elif kind == "directory":
        entry.mkdir()
    else:
        private(entry, NEW_BYTES)
        if kind == "group":
            entry.chmod(0o640)
        else:
            (tmp_path / "alias").hardlink_to(entry)
    with writer(tmp_path) as owner, pytest.raises(StateError):
        dispose(owner, ACCOUNT, ME, 20)
    assert entry.exists() or entry.is_symlink()
    assert slot_file(tmp_path).exists()
    assert outside.read_text() == "keep"
    assert slot_state(tmp_path) == "removing"
