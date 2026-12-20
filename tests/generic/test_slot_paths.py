#!/usr/bin/env python3
# Check validated slot paths against real files, links and special entries.
"""A path is handed out only for an absent or regular entry under a live writer."""

import os
from typing import TYPE_CHECKING

import pytest
from pin_support import TARGET, never, pending_instance, slot_file, write_key

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_files import read_pin
from compute_ops.core.state.pin_paths import slot_path
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("present", [False, True])
def test_slot_path_is_absolute_and_never_creates_the_file(
    tmp_path: Path, *, present: bool
) -> None:
    pending_instance(tmp_path)
    if present:
        slot_file(tmp_path).touch(mode=0o600)
    with writer(tmp_path) as owner:
        path = slot_path(owner, 1)
    assert path.is_absolute()
    assert path == slot_file(tmp_path)
    assert path.exists() is present
    with pytest.raises(StateError, match="Writer ownership"):
        slot_path(owner, 1)


@pytest.mark.parametrize("kind", ["link", "directory", "fifo"])
def test_links_and_special_entries_have_no_path(tmp_path: Path, kind: str) -> None:
    pending_instance(tmp_path)
    entry = slot_file(tmp_path)
    if kind == "link":
        entry.symlink_to(tmp_path / "elsewhere")
    elif kind == "directory":
        entry.mkdir()
    else:
        os.mkfifo(entry, 0o600)
    with writer(tmp_path) as owner:
        with pytest.raises(PinSlotError, match="non-regular"):
            slot_path(owner, 1)
        with pytest.raises(StateError):
            read_pin(owner, TARGET, never)
    assert not (tmp_path / "elsewhere").exists()


@pytest.mark.parametrize(
    ("kind", "refusal"),
    [
        ("hardlink", "multiply linked"),
        ("mode620", "Expected a private"),
        ("mode604", "Expected a private"),
    ],
)
def test_shared_or_exposed_files_have_no_path(
    tmp_path: Path, kind: str, refusal: str
) -> None:
    pending_instance(tmp_path)
    entry = slot_file(tmp_path)
    write_key(entry, "SHA256:first")
    if kind == "hardlink":
        os.link(entry, tmp_path / "alias")
    else:
        entry.chmod(0o620 if kind == "mode620" else 0o604)
    with writer(tmp_path) as owner:
        with pytest.raises(StateError, match=refusal):
            slot_path(owner, 1)
        with pytest.raises(StateError, match=refusal):
            read_pin(owner, TARGET, never)
    assert entry.read_text() == "key SHA256:first\n"
