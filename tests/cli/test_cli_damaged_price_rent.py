#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_damaged_price_rent.py
"""A damaged price of a bought volume is shown as unknown and the reuse rents."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged, tables
from cli_rent_support import Machine
from damaged_price_support import BOTH, HOURLY, MONTHLY, bought, saved_prices
from test_cli_rent_admission import MOUNT, attaching

if TYPE_CHECKING:
    from pathlib import Path

RATE = "Rate accepted when you bought it: "
UNKNOWN = "unknown (the saved price is damaged)"
REUSE = ("vast:77", "--volume", "vast:9", *MOUNT, "--yes")
WARNING = "Could not check for unrecorded resources"


def with_volume(folder: Path) -> Machine:
    """Return a machine listing volume 9, which an earlier rental bought."""
    machine = Machine(folder)
    attaching(machine)
    bought(machine.rig.bound)
    return machine


@pytest.mark.parametrize(
    ("sql", "shown"),
    [
        (MONTHLY, f"{UNKNOWN}; 0.001 USD/hour"),
        (HOURLY, f"0.09 USD/GB-month; {UNKNOWN}"),
        (BOTH, f"{UNKNOWN}; {UNKNOWN}"),
    ],
)
def test_the_reuse_rents_and_keeps_the_saved_value(
    tmp_path: Path, sql: str, shown: str
) -> None:
    machine = with_volume(tmp_path)
    root = machine.rig.access.root
    damaged(root, sql)
    before = saved_prices(root)
    done = machine.run(*REUSE)
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert f"{RATE}{shown}\n" in done.stderr
    assert WARNING not in done.stderr
    assert "Attached volume vast:9" in done.stdout
    assert machine.creates() == 1
    assert saved_prices(root) == before


def test_a_missing_volume_record_is_still_refused(tmp_path: Path) -> None:
    machine = with_volume(tmp_path)
    root = machine.rig.access.root
    damaged(root, "DELETE FROM volume_terms")
    before = tables(root)
    done = machine.run(*REUSE)
    assert done.exit_code == 1, (done.stderr, done.exception)
    said = done.stderr[done.stderr.rindex("Error: ") :]
    assert said.startswith("Error: Missing accepted terms for creation attempt")
    assert machine.creates() == 0
    assert tables(root) == before
