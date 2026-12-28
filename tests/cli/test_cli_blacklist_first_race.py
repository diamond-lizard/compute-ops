#!/usr/bin/env python3
# Create records from elsewhere while a blacklist add asks, with make pytest.
"""State another process made gets an ordinary add, or refuses another account."""

from dataclasses import replace
from typing import TYPE_CHECKING

from cli_blacklist_first_support import ADDED, add, desk
from library_api_support import empty_account
from state_support import ACCOUNT

from compute_ops.core.state.snapshots import local_evidence
from compute_ops.maintenance import (
    DurableStorage,
    MachineIds,
    bind_state,
    blacklist_machines_on_new_state,
    read_blacklist,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_the_machine_is_added_to_state_made_meanwhile(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes")

    def elsewhere() -> None:
        session = empty_account(operator.root, ACCOUNT)
        bind_state(session, DurableStorage(tmp_path))

    operator.during = elsewhere
    done = add(operator)
    assert (done.exit_code, done.stdout) == (0, ADDED), done.stderr
    assert len(read_blacklist(operator.root).entries) == 1


def test_an_entry_made_meanwhile_is_kept(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes")

    def elsewhere() -> None:
        session = empty_account(operator.root, ACCOUNT)
        durable = DurableStorage(tmp_path)
        theirs = MachineIds.of(7)
        blacklist_machines_on_new_state(session, durable, "vast", theirs, "theirs")

    operator.during = elsewhere
    done = add(operator)
    assert done.exit_code == 0, done.stderr
    assert done.stdout.startswith("vast machine 7 is already on the blacklist;")
    assert done.stdout.endswith("\nReason: theirs\n")
    [entry] = read_blacklist(operator.root).entries
    assert entry.reason == "theirs"


def test_state_made_meanwhile_for_another_account_is_left_alone(
    tmp_path: Path,
) -> None:
    operator = desk(tmp_path, "yes")
    other = replace(ACCOUNT, account_id="0009:other")

    def elsewhere() -> None:
        session = empty_account(operator.root, other)
        bind_state(session, DurableStorage(tmp_path))

    operator.during = elsewhere
    done = add(operator)
    assert (done.exit_code, done.stdout) == (1, ""), done.stderr
    assert "Account binding mismatch" in done.stderr
    assert read_blacklist(operator.root).entries == ()
    observed = local_evidence(operator.root).observed
    assert observed is not None
    assert observed.revision == 1
