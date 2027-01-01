#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_restore_unpriced.py
"""An unresolved volume with only a damaged price is released, then restored."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from cli_resource_action_support import Desk
from cli_restore_support import Machine, plain_backup
from damaged_price_support import HOURLY, MONTHLY
from fake_transport import ScriptedTransport
from rental_fixtures import running
from restore_preflight_support import active_database, damage
from state_fixtures import bind
from state_support import ACCOUNT
from volume_release_support import listing

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt


def _unclear(folder: Path, sql: str) -> tuple[Path, Attempt]:
    bound = bind(folder)
    with running(bound, FRESH) as execution:
        execution.unclear()
        sent = execution.attempt
    damage(active_database(bound.root), sql)
    return bound.root, sent


@pytest.mark.parametrize("sql", [MONTHLY, HOURLY])
def test_the_named_release_lets_the_restore_proceed(tmp_path: Path, sql: str) -> None:
    root, sent = _unclear(tmp_path, sql)
    machine = Machine(tmp_path, proof=ACCOUNT)
    backup = str(plain_backup(tmp_path))
    before = machine.run("--from", backup)
    assert (before.exit_code, machine.asked) == (1, 0), before.stderr
    ending = sent.attempt_id[-8:]
    assert f"volume whose name or label ends in _{ending}" in before.stderr
    command = f"compute-ops forget --rental-attempt {sent.attempt_id}"
    assert f"Then run {command}, and restore again." in before.stderr
    assert "cannot release this creation" not in before.stderr
    wire = ScriptedTransport([listing(), listing()])
    desk = Desk(tmp_path, root, wire, ACCOUNT, ["yes"])
    done = desk.invoke(forget_command, "--rental-attempt", sent.attempt_id)
    assert done.exit_code == 0, done.stderr
    after = machine.run("--from", backup)
    assert after.exit_code == 0, after.stderr


def test_a_missing_operation_beside_the_price_names_no_command(
    tmp_path: Path,
) -> None:
    root, _ = _unclear(tmp_path, MONTHLY)
    damage(active_database(root), "DELETE FROM operation")
    machine = Machine(tmp_path, proof=ACCOUNT)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, machine.asked) == (1, 0), result.stderr
    assert "cannot release this creation" in result.stderr
    assert "forget --" not in result.stderr
