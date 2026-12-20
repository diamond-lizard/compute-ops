#!/usr/bin/env python3
# Exercise exclusive slot file reservation after a committed pin intent.
"""An existing entry is refused untouched; a stale or settled intent cannot reserve."""

import stat
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from operation_support import update
from pin_support import pending_instance, slot_file, write_key
from state_support import ACCOUNT
from sync_support import syncing

from compute_ops.core.state.bootstrap import record_ssh
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_paths import slot_path
from compute_ops.core.state.pin_reserve import reserve_slot
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_reservation_is_private_empty_and_syncs_its_directory(tmp_path: Path) -> None:
    intent = pending_instance(tmp_path)
    sync = syncing(slot_file(tmp_path).parent)
    with writer(tmp_path, sync_directory=sync) as owner:
        path = reserve_slot(owner, intent)
        assert path == slot_path(owner, 1)
    info = path.stat()
    assert path == slot_file(tmp_path)
    assert (stat.S_IMODE(info.st_mode), info.st_size) == (0o600, 0)
    assert sync.seen == 1


@pytest.mark.parametrize("kind", ["file", "link", "directory"])
def test_existing_entry_is_refused_and_left_untouched(
    tmp_path: Path, kind: str
) -> None:
    intent = pending_instance(tmp_path)
    entry, outside = slot_file(tmp_path), tmp_path / "outside"
    if kind == "file":
        write_key(entry, "SHA256:old")
    elif kind == "link":
        entry.symlink_to(outside)
    else:
        entry.mkdir()
    with writer(tmp_path) as owner, pytest.raises(PinSlotError, match="exists"):
        reserve_slot(owner, intent)
    assert not outside.exists()
    assert (entry.is_symlink(), entry.is_dir()) == (kind == "link", kind == "directory")
    assert kind != "file" or entry.read_text() == "key SHA256:old\n"


def test_stale_or_settled_intent_cannot_reserve(tmp_path: Path) -> None:
    intent = pending_instance(tmp_path)
    forged = replace(intent, started_at=intent.started_at + 1)
    with writer(tmp_path) as owner:
        with pytest.raises(StateError, match="pending"):
            reserve_slot(owner, forged)
        with update(owner) as db:
            record_ssh(db, ACCOUNT, intent, 6)
        file = PinFile(intent.request.target, "SHA256:first")
        with update(owner) as db:
            settle_pin(db, ACCOUNT, intent, file, 7)
        with pytest.raises(StateError, match="pending"):
            reserve_slot(owner, intent)
    assert not slot_file(tmp_path).exists()


def test_failed_directory_sync_still_blocks_a_second_reservation(
    tmp_path: Path,
) -> None:
    intent = pending_instance(tmp_path)
    sync = syncing(slot_file(tmp_path).parent, fail=True)
    with (
        writer(tmp_path, sync_directory=sync) as owner,
        pytest.raises(StateError, match="Cannot sync"),
    ):
        reserve_slot(owner, intent)
    assert slot_file(tmp_path).exists()
    with writer(tmp_path) as owner, pytest.raises(PinSlotError, match="exists"):
        reserve_slot(owner, intent)


def test_expired_writer_cannot_reserve(tmp_path: Path) -> None:
    intent = pending_instance(tmp_path)
    with writer(tmp_path) as owner:
        pass
    with pytest.raises(StateError, match="Writer ownership"):
        reserve_slot(owner, intent)
    assert not slot_file(tmp_path).exists()
