#!/usr/bin/env python3
# Exercise same-endpoint key replacement on real files, with interruptions.
"""Neither key is usable while the replacement intent is pending."""

from typing import TYPE_CHECKING

import pytest
from host_sync_support import HostSync
from operation_support import update
from pin_replace_support import (
    NEW,
    NEW_BYTES,
    OLD,
    begin,
    recorded,
    settled_pin,
    sibling,
    viewed,
)
from pin_support import TARGET, fingerprints, slot_file
from state_support import ACCOUNT

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_replace import cancel_replacement, settle_replacement
from compute_ops.core.state.pin_replace_files import stage_replacement
from compute_ops.core.state.pin_replace_sibling import discard_leftover
from compute_ops.core.state.pin_sync import read_synced_pin
from compute_ops.core.state.pins import usable_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_verified_replacement_swaps_syncs_then_settles(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    sync = HostSync(tmp_path)
    with writer(tmp_path, sync_directory=sync) as owner:
        pending = begin(owner)
        stage_replacement(owner, pending, NEW_BYTES, fingerprints)
        assert sync.events == ["file", "dir", "dir"]
        assert slot_file(tmp_path).read_bytes() == NEW_BYTES
        assert not sibling(tmp_path).exists()
        before, saved = recorded(owner)
        assert before == pending
        assert saved is not None
        assert saved.file == OLD
        observed = read_synced_pin(owner, TARGET, fingerprints)
        assert observed == NEW
        assert sync.events[3:] == ["file", "dir"]
        with update(owner) as db:
            settle_replacement(db, ACCOUNT, pending, observed, 21)
        with update(owner) as db:
            settle_replacement(db, ACCOUNT, pending, observed, 22)
        after, saved = recorded(owner)
        assert after is None
        assert saved is not None
        assert saved.file == NEW
        assert saved.recorded_at == 21
        with viewed(owner) as db:
            assert usable_pin(db, ACCOUNT, TARGET, NEW)
            assert not usable_pin(db, ACCOUNT, TARGET, OLD)


@pytest.mark.parametrize(
    ("fail_at", "message"),
    [(1, "replacement file"), (2, "known-hosts directory")],
)
def test_interruption_before_the_swap_keeps_the_old_key_and_cancels(
    tmp_path: Path, fail_at: int, message: str
) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path, sync_directory=HostSync(tmp_path, fail_at)) as owner:
        pending = begin(owner)
        with pytest.raises(StateError, match=message):
            stage_replacement(owner, pending, NEW_BYTES, fingerprints)
    assert slot_file(tmp_path).read_bytes() == b"key SHA256:first\n"
    assert sibling(tmp_path).exists()
    with writer(tmp_path) as owner:
        assert recorded(owner)[0] == pending
        seen = read_synced_pin(owner, TARGET, fingerprints)
        assert seen == OLD
        with viewed(owner) as db:
            assert not usable_pin(db, ACCOUNT, TARGET, seen)
        assert discard_leftover(owner, TARGET.slot)
        assert not discard_leftover(owner, TARGET.slot)
        with update(owner) as db:
            cancel_replacement(db, ACCOUNT, pending, seen)
        after, saved = recorded(owner)
        assert after is None
        assert saved is not None
        assert saved.file == OLD
        with viewed(owner) as db:
            assert usable_pin(db, ACCOUNT, TARGET, OLD)
        retry = begin(owner, at=30)
        stage_replacement(owner, retry, NEW_BYTES, fingerprints)
    assert slot_file(tmp_path).read_bytes() == NEW_BYTES
