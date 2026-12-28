#!/usr/bin/env python3
# Run a first blacklist add of several machines, with make pytest.
"""A yes lists them all; an add which is too large asks and reads nothing."""

from typing import TYPE_CHECKING

from cli_blacklist_first_support import QUESTION, add, desk
from library_api_support import empty_account
from state_support import ACCOUNT

from compute_ops.maintenance import (
    DurableStorage,
    MachineIds,
    blacklist_machines_on_new_state,
    read_blacklist,
)

if TYPE_CHECKING:
    from pathlib import Path


def _listed(root: Path) -> list[int]:
    return [entry.machine.machine_id for entry in read_blacklist(root).entries]


def test_yes_creates_records_with_every_machine_listed(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes")
    done = add(operator, numbers="10-12,2")
    said = "Added 4 vast machines to the blacklist.\nReason: No reason was given\n"
    assert (done.exit_code, done.stdout) == (0, said), done.stderr
    assert done.stderr.count(QUESTION) == 1
    assert _listed(operator.root) == [2, 10, 11, 12]


def test_state_made_meanwhile_keeps_its_entry_and_gets_the_rest(
    tmp_path: Path,
) -> None:
    operator = desk(tmp_path, "yes")

    def elsewhere() -> None:
        session = empty_account(operator.root, ACCOUNT)
        durable = DurableStorage(tmp_path)
        theirs = MachineIds.of(8)
        blacklist_machines_on_new_state(session, durable, "vast", theirs, "theirs")

    operator.during = elsewhere
    done = add(operator, numbers="7-9")
    said = (
        "Added 2 vast machines to the blacklist.\nReason: No reason was given\n"
        "1 was already on it; its entry is unchanged.\n"
    )
    assert (done.exit_code, done.stdout) == (0, said), done.stderr
    assert _listed(operator.root) == [7, 8, 9]


def test_too_many_machines_read_no_key_and_ask_nothing(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes")
    done = add(operator, numbers="456-7890")
    assert (done.exit_code, done.stdout) == (2, "")
    said = "456-7890 covers 7,435 machines; at most 1,000 can be added at once"
    assert said in done.stderr
    assert (operator.prompts, operator.entries) == ([], [])
    assert not operator.root.exists()
