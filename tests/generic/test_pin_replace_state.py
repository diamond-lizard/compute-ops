#!/usr/bin/env python3
# Exercise admission and settlement of same-endpoint key replacement in SQL.
"""A replacement is explicit, grants no trust while pending, and fails closed."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from operation_support import update
from pin_replace_support import OLD, begin, recorded, settled_pin
from pin_support import TARGET, pending_instance
from state_support import ACCOUNT

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_evidence import PinFile, PinRequest
from compute_ops.core.state.pin_replace import (
    begin_replacement,
)
from compute_ops.core.state.pin_writes import begin_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

OTHER = replace(TARGET, endpoint="other.invalid:22")
SECOND_KEY = PinRequest(TARGET, expected_fingerprint="SHA256:second")


@pytest.mark.parametrize(
    ("request_", "previous"),
    [
        (SECOND_KEY, PinFile(TARGET, "SHA256:rogue")),
        (SECOND_KEY, PinFile(TARGET, None)),
        (PinRequest(TARGET, expected_fingerprint="SHA256:first"), OLD),
        (PinRequest(TARGET, attempt_id="attempt"), OLD),
        (
            PinRequest(OTHER, expected_fingerprint="SHA256:second"),
            PinFile(OTHER, "SHA256:first"),
        ),
        (SECOND_KEY, PinFile(OTHER, "SHA256:first")),
    ],
)
def test_admission_needs_the_exact_recorded_key_and_a_different_new_one(
    tmp_path: Path, request_: PinRequest, previous: PinFile
) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        before = recorded(owner)
        with (
            pytest.raises(StateError, match="exact recorded key"),
            update(owner) as db,
        ):
            begin_replacement(db, ACCOUNT, request_, previous, 20)
        assert recorded(owner) == before
        assert before[0] is None


def test_a_slot_without_a_recorded_key_is_refused(tmp_path: Path) -> None:
    pending_instance(tmp_path)
    with writer(tmp_path) as owner:
        before = recorded(owner)
        with (
            pytest.raises(StateError, match="exact recorded key"),
            update(owner) as db,
        ):
            begin_replacement(db, ACCOUNT, SECOND_KEY, OLD, 20)
        assert recorded(owner) == before


def test_only_one_write_can_be_pending(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        pending = begin(owner)
        with pytest.raises(StateError, match="Settle the pending"), update(owner) as db:
            begin_replacement(db, ACCOUNT, SECOND_KEY, OLD, 21)
        assert recorded(owner)[0] == pending


def test_the_ordinary_route_still_refuses_a_conflicting_identity(
    tmp_path: Path,
) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        with (
            pytest.raises(StateError, match="Conflicting identity"),
            update(owner) as db,
        ):
            begin_pin(db, ACCOUNT, SECOND_KEY, OLD, 20)
        assert recorded(owner)[0] is None
