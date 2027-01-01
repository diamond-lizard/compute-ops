#!/usr/bin/env python3
# Check resume over restored state whose record was damaged after installing.
"""Real restoration and damaged rows; the wire, owner and operator are fakes."""

from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import damaged, tables
from cli_restore_support import Machine
from damaged_price_support import BOTH, HOURLY, MONTHLY, saved_prices
from damaged_rate_support import DISK, unchecked
from destroy_records import instance
from destroy_support import site
from pin_support import fingerprints
from restore_preflight_support import fresh_unclear
from state_support import ACCOUNT

from compute_ops.maintenance import backup_state

if TYPE_CHECKING:
    from pathlib import Path

UNKNOWN = "unknown (the saved price is damaged)"


def _restored(folder: Path) -> tuple[Machine, str]:
    """Install a backup holding an unresolved creation; return what was said."""
    with fresh_unclear(folder):
        pass
    machine = Machine(folder, proof=ACCOUNT)
    backup = backup_state(folder / "state", fingerprints).path
    done = machine.run("--from", str(backup))
    assert done.exit_code == 5, done.stdout + done.stderr
    return machine, done.stdout


def test_an_undamaged_recovery_names_the_resume_command(tmp_path: Path) -> None:
    machine, said = _restored(tmp_path)
    assert "Next: compute-ops restore-state --resume" in said
    resumed = machine.run("--resume")
    assert resumed.exit_code == 5, resumed.stdout + resumed.stderr
    assert "Next: compute-ops restore-state --resume" in resumed.stdout
    assert "Resuming will stop" not in resumed.stdout


@pytest.mark.parametrize(
    ("sql", "monthly", "hourly"),
    [
        (MONTHLY, UNKNOWN, "0.001 USD"),
        (HOURLY, "0.09 USD", UNKNOWN),
        (BOTH, UNKNOWN, UNKNOWN),
    ],
)
def test_a_damaged_volume_price_is_shown_as_unknown_on_resume(
    tmp_path: Path, sql: str, monthly: str, hourly: str
) -> None:
    machine, _ = _restored(tmp_path)
    damaged(machine.root, sql)
    before = saved_prices(machine.root)
    done = machine.run("--resume")
    assert done.exit_code == 5, (done.stdout, done.exception)
    assert f"storage {monthly} per GB-month" in done.stdout
    assert f"storage {hourly} per hour" in done.stdout
    assert "Next: compute-ops restore-state --resume" in done.stdout
    assert saved_prices(machine.root) == before


def test_a_damaged_record_names_no_next_command(tmp_path: Path) -> None:
    machine, _ = _restored(tmp_path)
    unchecked(machine.root, DISK)
    before = tables(machine.root)
    done = machine.run("--resume")
    assert done.exit_code == 5, done.stdout + done.stderr
    assert "RECOVERY MODE IS ACTIVE (damaged)" in done.stdout
    assert "cannot be read" in done.stdout
    assert "Resuming will stop at the same record." in done.stdout
    assert "new rentals stay blocked" in done.stdout
    assert "Check the Vast console for resources that may be billing" in done.stdout
    assert "Next:" not in done.stdout
    assert "Record not listed:" not in done.stdout
    assert tables(machine.root) == before


def test_a_lost_damaged_instance_is_sent_to_the_console_first(tmp_path: Path) -> None:
    # The site keeps its state where the machine restores: tmp_path / "state".
    place = site(tmp_path)
    backup = backup_state(place.access.root, fingerprints).path
    instance(place, unseen=True)
    damaged(place.access.root, "UPDATE resource SET native_id = '1'")
    machine = Machine(tmp_path, proof=place.bound.account)
    assert machine.root == place.access.root
    done = machine.run("--from", str(backup))
    assert done.exit_code == 1, done.stdout + done.stderr
    assert "check instance vast:9 in the Vast console" in done.stderr
    assert "cannot destroy or keep it" in done.stderr
    assert "compute-ops forget --instance vast:9 --force" in done.stderr
    for verb in ("destroy-instance", "adopt --instance"):
        assert f"{verb} vast:9" not in done.stderr
