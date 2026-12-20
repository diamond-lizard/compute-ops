#!/usr/bin/env python3
# Exercise admission and settlement of same-endpoint key replacement in SQL.
"""A replacement is explicit, grants no trust while pending, and fails closed."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from operation_support import update
from pin_replace_support import NEW, OLD, begin, recorded, settled_pin
from pin_support import TARGET
from state_support import ACCOUNT

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_evidence import PinFile, PinRequest
from compute_ops.core.state.pin_replace import (
    cancel_replacement,
    settle_replacement,
)
from compute_ops.core.state.pin_settlement import abandon_replacement, settle_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin

OTHER = replace(TARGET, endpoint="other.invalid:22")
SECOND_KEY = PinRequest(TARGET, expected_fingerprint="SHA256:second")


def test_ordinary_settlement_and_abandonment_cannot_close_a_replacement(
    tmp_path: Path,
) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        pending = begin(owner)
        before = recorded(owner)
        for seen in (PinFile(TARGET, None), OLD):
            refuses_settle_pin(owner, pending, seen)
        with pytest.raises(StateError, match="unchanged"), update(owner) as db:
            abandon_replacement(db, ACCOUNT, pending, OLD)
        assert recorded(owner) == before
        assert before[0] == pending


def test_settlement_and_cancellation_demand_the_matching_verified_key(
    tmp_path: Path,
) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        pending = begin(owner)
        before = recorded(owner)
        for seen in (PinFile(TARGET, None), OLD, PinFile(TARGET, "SHA256:other")):
            refuses_settle_replacement(owner, pending, seen)
        for seen in (PinFile(TARGET, None), NEW, PinFile(OTHER, "SHA256:first")):
            refuses_cancel_replacement(owner, pending, seen)
        assert recorded(owner) == before


def refuses_settle_pin(owner: WriterLock, pending: PendingPin, seen: PinFile) -> None:
    with pytest.raises(StateError, match="verified new key"), update(owner) as db:
        settle_pin(db, ACCOUNT, pending, seen, 21)


def refuses_settle_replacement(
    owner: WriterLock, pending: PendingPin, seen: PinFile
) -> None:
    with pytest.raises(StateError, match="verified new key"), update(owner) as db:
        settle_replacement(db, ACCOUNT, pending, seen, 21)


def refuses_cancel_replacement(
    owner: WriterLock, pending: PendingPin, seen: PinFile
) -> None:
    with pytest.raises(StateError, match="unchanged previous"), update(owner) as db:
        cancel_replacement(db, ACCOUNT, pending, seen)
