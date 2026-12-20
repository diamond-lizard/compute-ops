#!/usr/bin/env python3
# Exercise same-endpoint key replacement on real files, with interruptions.
"""The old key stays authoritative until the new one is verified durable."""

from typing import TYPE_CHECKING

import pytest
from host_sync_support import HostSync
from operation_support import update
from pin_replace_support import (
    NEW,
    NEW_BYTES,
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
from compute_ops.core.state.pin_sync import read_synced_pin
from compute_ops.core.state.pins import usable_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_interruption_after_the_swap_settles_only_the_new_key(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path, sync_directory=HostSync(tmp_path, 3)) as owner:
        pending = begin(owner)
        with pytest.raises(StateError, match="known-hosts directory"):
            stage_replacement(owner, pending, NEW_BYTES, fingerprints)
    assert slot_file(tmp_path).read_bytes() == NEW_BYTES
    assert not sibling(tmp_path).exists()
    with writer(tmp_path) as owner:
        seen = read_synced_pin(owner, TARGET, fingerprints)
        assert seen == NEW
        with viewed(owner) as db:
            assert not usable_pin(db, ACCOUNT, TARGET, NEW)
        with pytest.raises(StateError, match="unchanged previous"), update(owner) as db:
            cancel_replacement(db, ACCOUNT, pending, seen)
        assert recorded(owner)[0] == pending
        with update(owner) as db:
            settle_replacement(db, ACCOUNT, pending, seen, 25)
        with viewed(owner) as db:
            assert usable_pin(db, ACCOUNT, TARGET, NEW)
