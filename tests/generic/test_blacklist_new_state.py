#!/usr/bin/env python3
# Check blacklist_machines_on_new_state on real state with make pytest.
"""It creates state listing the machines, or adds to the account's own state."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from library_api_support import empty_account
from state_support import ACCOUNT

from compute_ops.core.state.snapshots import local_evidence
from compute_ops.maintenance import (
    DurableStorage,
    MachineIds,
    blacklist_machines_on_new_state,
    read_blacklist,
)
from compute_ops.types import StateError

if TYPE_CHECKING:
    from pathlib import Path

ONE = MachineIds.of(7)


def test_it_creates_state_once_and_keeps_the_first_entry(tmp_path: Path) -> None:
    root = tmp_path / "state"
    durable = DurableStorage(tmp_path)
    session = empty_account(root, ACCOUNT)
    done = blacklist_machines_on_new_state(session, durable, "vast", ONE, "x" * 250)
    [entry] = done.added
    assert (entry.reason, done.already_listed) == ("x" * 200 + "...", ())
    assert read_blacklist(root).entries == (entry,)
    again = blacklist_machines_on_new_state(session, durable, "vast", ONE, "other")
    assert (again.added, again.already_listed) == ((), (entry,))
    more = MachineIds.parse("7-8")
    next_one = blacklist_machines_on_new_state(session, durable, "vast", more)
    assert [new.machine.machine_id for new in next_one.added] == [8]
    assert next_one.already_listed == (entry,)
    before = local_evidence(root).observed
    other = empty_account(root, replace(ACCOUNT, account_id="0009:other"))
    with pytest.raises(StateError, match="Account binding mismatch"):
        blacklist_machines_on_new_state(other, durable, "vast", MachineIds.of(9))
    assert local_evidence(root).observed == before
    assert len(read_blacklist(root).entries) == 2


def test_new_state_lists_every_machine_at_once(tmp_path: Path) -> None:
    root = tmp_path / "state"
    session = empty_account(root, ACCOUNT)
    ids = MachineIds.parse("10-12,2")
    done = blacklist_machines_on_new_state(
        session, DurableStorage(tmp_path), "vast", ids, "bad"
    )
    assert [new.machine.machine_id for new in done.added] == [2, 10, 11, 12]
    assert {(new.added_at, new.reason) for new in done.added} == {
        (done.added[0].added_at, "bad")
    }
    assert read_blacklist(root).entries == done.added
    observed = local_evidence(root).observed
    assert observed is not None
    assert observed.revision == 1


@pytest.mark.parametrize(
    ("ids", "reason", "said"),
    [(ONE, " \t", "cannot be blank"), (MachineIds.parse("1-1001"), None, "1,001")],
    ids=["blank", "too-many"],
)
def test_a_refused_add_creates_nothing(
    tmp_path: Path, ids: MachineIds, reason: str | None, said: str
) -> None:
    root = tmp_path / "state"
    session = empty_account(root, ACCOUNT)
    durable = DurableStorage(tmp_path)
    with pytest.raises(ValueError, match=said):
        blacklist_machines_on_new_state(session, durable, "vast", ids, reason)
    assert not root.exists()
