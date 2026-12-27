#!/usr/bin/env python3
# Exercise slot identity, bounds and retirement with make pytest.
"""Check stable pin filenames independently of remote resource identifiers."""

import os
import sqlite3
from typing import TYPE_CHECKING

import pytest
from attempt_support import EMPTY_PINS, INSTANCE, POLICY, prepared
from state_support import ACCOUNT, SECOND, new_id, observed, staged

from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.pin_allocation import allocate_slot, next_slot
from compute_ops.core.state.pin_slots import PinSlotError, check_bounds, slot_name
from compute_ops.core.state.schema import MAX_INTEGER
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from pathlib import Path


def test_absolute_pin_path_includes_filename_and_terminator(tmp_path: Path) -> None:
    directory = tmp_path / "\u03bb" / "known-hosts"
    sample = directory / "7fffffffffffffff"
    size = len(os.fsencode(sample))
    check_bounds(directory, 16, size + 1)
    with pytest.raises(PinSlotError, match="too long"):
        check_bounds(directory, 16, size)
    with pytest.raises(PinSlotError, match="filename"):
        check_bounds(directory, 15, size + 1)


def test_same_suffix_in_two_accounts_has_distinct_slots(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    native = "../" + "\u03bb" * 8192
    left = ResourceId(ACCOUNT.provider, native)
    right = ResourceId(SECOND.provider, native)
    with change(path, owner, first, ACCOUNT) as db:
        a = allocate_slot(db, left, EMPTY_PINS, 1)
    with change(path, owner, observed(path), SECOND) as db:
        b = allocate_slot(db, right, EMPTY_PINS, 2)
    assert slot_name(a) == "0000000000000001"
    assert slot_name(b) == "0000000000000002"
    with snapshot(path) as db:
        rows = db.execute("SELECT instance_id FROM pin_slot ORDER BY slot").fetchall()
        assert rows == [(native,), (native,)]


def test_removing_reserves_the_identity_and_retired_reserves_the_slot(
    tmp_path: Path,
) -> None:
    path, owner, first = staged(tmp_path)
    key = ResourceId(ACCOUNT.provider, "001")
    with change(path, owner, first, ACCOUNT) as db:
        slot = allocate_slot(db, key, EMPTY_PINS, 1)
        db.execute("UPDATE pin_slot SET state = 'removing'")
        with pytest.raises(PinSlotError, match="Conflicting"):
            allocate_slot(db, key, EMPTY_PINS, 2)
        db.execute("UPDATE pin_slot SET state = 'retired'")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM pin_slot")
        new = allocate_slot(db, key, EMPTY_PINS, 3)
        assert new > slot
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE pin_slot SET instance_id = '2'")


def test_last_available_slot_then_exhaustion(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    key = ResourceId(ACCOUNT.provider, "last")
    with change(path, owner, first, ACCOUNT) as db:
        db.execute(
            "INSERT INTO pin_slot VALUES (?, ?, 'old', 'retired', 1)",
            (MAX_INTEGER - 1, key.provider),
        )
        slot = allocate_slot(db, key, EMPTY_PINS, 2)
        assert slot_name(slot) == "7fffffffffffffff"
        # Its instance is gone: an active slot without one would refuse the rental.
        db.execute("UPDATE pin_slot SET state = 'removing' WHERE slot = ?", (slot,))
        db.execute("UPDATE pin_slot SET state = 'retired' WHERE slot = ?", (slot,))
    with snapshot(path) as db, pytest.raises(PinSlotError, match="exhausted"):
        next_slot(db, EMPTY_PINS)
    current = observed(path)
    with (
        pytest.raises(PinSlotError, match="exhausted"),
        change(path, owner, current, ACCOUNT) as db,
    ):
        start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 3)
    assert observed(path) == current
