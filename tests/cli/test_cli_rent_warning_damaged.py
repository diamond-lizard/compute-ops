#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_rent_warning_damaged.py
"""Damaged terms of a running rental stop the next one; missing ones only warn."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from cli_damaged_records_support import damaged, value
from cli_rent_support import Machine
from damaged_rate_support import DISK, HOURLY, unchecked

if TYPE_CHECKING:
    from pathlib import Path

WARNING = "Could not check for unrecorded resources"


def rented(folder: Path) -> Machine:
    """Rent once, leaving a recorded and seen instance the account still lists."""
    machine = Machine(folder)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 0, done.stderr
    assert machine.wire.record is not None
    return machine


def searches(machine: Machine) -> int:
    """Count the offer searches, which follow the warning check."""
    sent = machine.wire.sent("POST")
    return sum(urlsplit(item.url).path == "/api/v0/bundles/" for item in sent)


@pytest.mark.parametrize(
    ("sql", "said"),
    [
        (HOURLY, "A saved price of instance vast:4242 is damaged"),
        (DISK, "creation attempt {} cannot be read"),
    ],
    ids=["price", "other"],
)
def test_a_damaged_record_stops_before_anything_is_sent(
    tmp_path: Path, sql: str, said: str
) -> None:
    machine = rented(tmp_path)
    root = machine.rig.access.root
    attempt = value(root, "SELECT attempt_id FROM attempt")
    unchecked(root, sql)
    before = searches(machine)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert isinstance(done.exception, SystemExit)
    assert said.format(attempt) in done.stderr
    assert WARNING not in done.stderr
    assert searches(machine) == before
    assert machine.creates() == 1


def test_missing_terms_are_warned_about_and_the_run_goes_on(tmp_path: Path) -> None:
    machine = rented(tmp_path)
    damaged(machine.rig.access.root, "DELETE FROM instance_terms")
    machine.wire.offers = []
    before = searches(machine)
    done = machine.run("vast:77", "--yes")
    assert done.exit_code == 1, (done.stderr, done.exception)
    assert f"{WARNING}: Missing accepted terms" in done.stderr
    assert searches(machine) > before
    assert machine.creates() == 1
