#!/usr/bin/env python3
# Run blacklist add where no records exist, with make pytest.
"""A yes creates records listing the machine; without one nothing is created."""

from typing import TYPE_CHECKING

import pytest
from cli_blacklist_first_support import ADDED, QUESTION, add, command_on, desk
from cli_rent_support import Machine
from state_fixtures import bind, viewed
from state_support import ACCOUNT

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.transactions import stamp
from compute_ops.maintenance import read_blacklist

if TYPE_CHECKING:
    from pathlib import Path


def test_yes_creates_records_with_the_machine_listed(tmp_path: Path) -> None:
    operator = desk(tmp_path, "yes")
    done = add(operator)
    assert (done.exit_code, done.stdout) == (0, ADDED), done.stderr
    assert done.stderr.count(QUESTION) == 1
    assert (len(operator.prompts), len(operator.entries)) == (1, 1)
    with viewed(operator.root) as db:
        verify_account(db, ACCOUNT)
        assert stamp(db).revision == 1
    [entry] = read_blacklist(operator.root).entries
    assert (entry.machine.machine_id, entry.reason) == (7, "No reason was given")
    again = add(operator, "--reason", "other")
    assert again.exit_code == 0, again.stderr
    assert "is already on the blacklist" in again.stdout
    assert QUESTION not in again.stderr
    assert (len(operator.prompts), len(operator.entries)) == (1, 1)


@pytest.mark.parametrize("present", [False, True], ids=["missing", "empty"])
@pytest.mark.parametrize(
    ("terminal", "said"),
    [
        (True, "was declined; nothing was created."),
        (False, "needs an answer at a terminal"),
    ],
    ids=["no", "no-tty"],
)
def test_without_a_yes_nothing_is_created(
    tmp_path: Path, said: str, *, terminal: bool, present: bool
) -> None:
    operator = desk(tmp_path, "no")
    operator.terminal = terminal
    if present:
        operator.root.mkdir(mode=0o700)
    done = add(operator)
    assert (done.exit_code, done.stdout) == (1, "")
    assert said in done.stderr
    assert operator.root.exists() == present
    assert not present or list(operator.root.iterdir()) == []


def test_records_are_created_where_a_link_leads(tmp_path: Path) -> None:
    real = tmp_path / "real"
    real.mkdir(mode=0o700)
    link = tmp_path / "link"
    link.symlink_to(real)
    done = add(desk(tmp_path, "yes", root=link))
    assert (done.exit_code, done.stdout) == (0, ADDED), done.stderr
    assert str(link) in done.stderr
    assert link.is_symlink()
    assert (real / "active").is_dir()
    assert len(read_blacklist(real).entries) == 1


def test_existing_records_need_no_provider_settings(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    operator = desk(tmp_path, root=bound.root, proof=bound.account)
    done = operator.invoke(
        command_on, "add", "--provider", "vast", "7", without=("providers",)
    )
    assert (done.exit_code, done.stdout) == (0, ADDED), done.stderr
    assert (operator.prompts, operator.entries) == ([], [])


def test_a_rental_after_such_an_add_asks_nothing_about_records(
    tmp_path: Path,
) -> None:
    machine = Machine(tmp_path)
    root = tmp_path / "fresh"
    listed = desk(tmp_path, "yes", root=root, proof=machine.rig.bound.account)
    assert add(listed).exit_code == 0
    done = machine.run("vast:77", "--yes", state_dir=str(root))
    assert done.exit_code == 0, done.stderr
    assert QUESTION not in done.stderr
    assert machine.creates() == 1
    assert len(read_blacklist(root).entries) == 1
