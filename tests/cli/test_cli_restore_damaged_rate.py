#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_restore_damaged_rate.py
"""A damaged instance price on resume and before a restore."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged
from cli_resource_action_destroy_support import DESTROY, desk
from cli_resource_action_support import Desk
from cli_restore_support import Machine, plain_backup
from damaged_rate_support import HOURLY, UNKNOWN, saved_rates
from destroy_answers import DELETED, EMPTY, GONE, LIVE
from destroy_records import instance
from destroy_support import site
from fake_transport import ScriptedTransport
from rental_fixtures import running
from restore_preflight_support import active_database, damage
from returned_adoption_support import forgotten_unseen
from sighting_restore_support import backup, restore_over
from state_fixtures import bind
from state_support import ACCOUNT
from test_cli_restore_damaged import _restored

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.cli.restore_blocker_text import blocker_lines
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused

if TYPE_CHECKING:
    from pathlib import Path


def test_the_price_is_shown_as_unknown_on_resume(tmp_path: Path) -> None:
    machine, _ = _restored(tmp_path)
    damaged(machine.root, HOURLY)
    before = saved_rates(machine.root)
    done = machine.run("--resume")
    assert done.exit_code == 5, (done.stdout, done.exception)
    assert f"compute {UNKNOWN} per hour" in done.stdout
    assert "Next: compute-ops restore-state --resume" in done.stdout
    assert saved_rates(machine.root) == before


def test_the_named_release_lets_the_restore_proceed(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound) as execution:
        execution.unclear()
        attempt = execution.attempt.attempt_id
    damage(active_database(bound.root), HOURLY)
    machine = Machine(tmp_path, proof=ACCOUNT)
    source = str(plain_backup(tmp_path))
    before = machine.run("--from", source)
    assert (before.exit_code, machine.asked) == (1, 0), before.stderr
    command = f"compute-ops forget --rental-attempt {attempt}"
    assert f"Then run {command}, and restore again." in before.stderr
    assert "cannot release this creation" not in before.stderr
    wire = ScriptedTransport([EMPTY, EMPTY, EMPTY, EMPTY])
    at = Desk(tmp_path, bound.root, wire, ACCOUNT, ["yes"])
    done = at.invoke(forget_command, "--rental-attempt", attempt)
    assert done.exit_code == 0, (done.stderr, done.exception)
    after = machine.run("--from", source)
    assert after.exit_code == 0, after.stderr


def test_a_listed_forgotten_instance_is_destroyed_then_restored(
    tmp_path: Path,
) -> None:
    place = site(tmp_path / "s")
    older = backup(place)
    forgotten_unseen(place)
    damaged(place.access.root, HOURLY)
    refused = restore_over(tmp_path, place, older)
    assert isinstance(refused, Refused)
    assert refused.preview is not None
    said = "\n".join(blocker_lines(refused.preview))
    assert "If Vast lists it: compute-ops destroy-instance vast:9 removes it" in said
    assert "no command here ends this" in said
    assert "cannot destroy or forget it" not in said
    at = desk(place, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert isinstance(restore_over(tmp_path, place, older), Installed)


def test_the_named_destroy_lets_the_restore_proceed(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    older = backup(place)
    instance(place, unseen=True)
    damaged(place.access.root, HOURLY)
    assert isinstance(restore_over(tmp_path, place, older), Refused)
    at = desk(place, tmp_path, GONE, GONE, EMPTY, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert isinstance(restore_over(tmp_path, place, older), Installed)
