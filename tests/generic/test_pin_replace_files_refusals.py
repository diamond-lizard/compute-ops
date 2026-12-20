#!/usr/bin/env python3
# Exercise same-endpoint key replacement on real files, with interruptions.
"""Neither key is usable while the replacement intent is pending."""

from typing import TYPE_CHECKING

import pytest
from operation_support import update
from pin_replace_support import (
    NEW_BYTES,
    begin,
    settled_pin,
    sibling,
)
from pin_support import TARGET, fingerprints, never, slot_file
from state_support import ACCOUNT

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_replace import settle_replacement
from compute_ops.core.state.pin_replace_files import stage_replacement
from compute_ops.core.state.pin_replace_sibling import discard_leftover
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.pin_sync import read_synced_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_wrong_bytes_never_replace_and_leave_a_resolvable_sibling(
    tmp_path: Path,
) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        pending = begin(owner)
        with pytest.raises(PinSlotError, match="intended key"):
            stage_replacement(owner, pending, b"key SHA256:other\n", fingerprints)
        assert slot_file(tmp_path).read_bytes() == b"key SHA256:first\n"
        assert discard_leftover(owner, TARGET.slot)
        with pytest.raises(PinSlotError, match="intended key"):
            stage_replacement(owner, pending, b"", fingerprints)
        assert discard_leftover(owner, TARGET.slot)
        stage_replacement(owner, pending, NEW_BYTES, fingerprints)
    assert slot_file(tmp_path).read_bytes() == NEW_BYTES


def test_a_changed_old_file_is_refused_before_any_sibling_exists(
    tmp_path: Path,
) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        pending = begin(owner)
        slot_file(tmp_path).write_bytes(b"key SHA256:rogue\n")
        with pytest.raises(PinSlotError, match="no longer holds"):
            stage_replacement(owner, pending, NEW_BYTES, fingerprints)
        slot_file(tmp_path).unlink()
        with pytest.raises(PinSlotError, match="no longer holds"):
            stage_replacement(owner, pending, NEW_BYTES, never)
    assert not sibling(tmp_path).exists()


def test_a_stale_or_settled_intent_cannot_stage(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        pending = begin(owner)
        stage_replacement(owner, pending, NEW_BYTES, fingerprints)
        observed = read_synced_pin(owner, TARGET, fingerprints)
        with update(owner) as db:
            settle_replacement(db, ACCOUNT, pending, observed, 21)
        with pytest.raises(StateError, match="No matching pending"):
            stage_replacement(owner, pending, NEW_BYTES, fingerprints)
