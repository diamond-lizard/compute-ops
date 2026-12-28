#!/usr/bin/env python3
# Check blacklist_on_new_state on real state with make pytest.
"""It creates state listing the machine, or adds to the account's own state."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from library_api_support import empty_account
from state_support import ACCOUNT

from compute_ops.core.state.snapshots import local_evidence
from compute_ops.maintenance import (
    DurableStorage,
    Machine,
    blacklist_on_new_state,
    read_blacklist,
)
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

MACHINE = Machine("vast", 7)


def test_it_creates_state_once_and_keeps_the_first_entry(tmp_path: Path) -> None:
    root = tmp_path / "state"
    durable = DurableStorage(tmp_path)
    session = empty_account(root, ACCOUNT)
    done = blacklist_on_new_state(session, durable, MACHINE, "x" * 250)
    assert (done.added, done.entry.reason) == (True, "x" * 200 + "...")
    assert read_blacklist(root).entries == (done.entry,)
    again = blacklist_on_new_state(session, durable, MACHINE, "other")
    assert (again.added, again.entry) == (False, done.entry)
    next_one = blacklist_on_new_state(session, durable, Machine("vast", 8))
    assert next_one.added
    before = local_evidence(root).observed
    other = empty_account(root, replace(ACCOUNT, account_id="0009:other"))
    with pytest.raises(StateError, match="Account binding mismatch"):
        blacklist_on_new_state(other, durable, Machine("vast", 9))
    assert local_evidence(root).observed == before
    assert len(read_blacklist(root).entries) == 2


def test_a_blank_reason_creates_nothing(tmp_path: Path) -> None:
    root = tmp_path / "state"
    session = empty_account(root, ACCOUNT)
    with pytest.raises(ValueError, match="cannot be blank"):
        blacklist_on_new_state(session, DurableStorage(tmp_path), MACHINE, " \t")
    assert not root.exists()
