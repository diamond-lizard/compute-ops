#!/usr/bin/env python3
# Exercise admission and settlement of same-endpoint key replacement in SQL.
"""A replacement is explicit, grants no trust while pending, and fails closed."""

from dataclasses import replace
from typing import TYPE_CHECKING

from operation_support import update
from pin_replace_support import NEW, OLD, begin, recorded, settled_pin, viewed
from pin_support import TARGET
from state_support import ACCOUNT

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_evidence import PinRequest
from compute_ops.core.state.pin_replace import (
    settle_replacement,
)
from compute_ops.core.state.pin_standing import PinUse, pin_standing
from compute_ops.core.state.pins import usable_pin

if TYPE_CHECKING:
    from pathlib import Path


OTHER = replace(TARGET, endpoint="other.invalid:22")
SECOND_KEY = PinRequest(TARGET, expected_fingerprint="SHA256:second")


def test_a_pending_replacement_grants_no_trust_to_either_key(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        with viewed(owner) as db:
            assert usable_pin(db, ACCOUNT, TARGET, OLD)
        begin(owner)
        with viewed(owner) as db:
            assert not any(usable_pin(db, ACCOUNT, TARGET, key) for key in (OLD, NEW))
            assert all(
                pin_standing(db, ACCOUNT, TARGET, key).use is PinUse.NONE
                for key in (OLD, NEW)
            )


def test_a_replacement_records_an_independent_key_in_place(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    with writer(tmp_path) as owner:
        _, first = recorded(owner)
        assert first is not None
        pending = begin(owner)
        with update(owner) as db:
            settle_replacement(db, ACCOUNT, pending, NEW, 21)
        after, saved = recorded(owner)
        assert after is None
        assert saved is not None
        assert saved.file == NEW
        assert saved.source.value == "independent"
        assert saved.file.target == first.file.target
