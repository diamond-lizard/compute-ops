#!/usr/bin/env python3
# Check restore-state over damaged unresolved creations with make pytest.
"""Real damaged rows: a command is named only where it still works."""

from typing import TYPE_CHECKING

from attempt_support import FRESH
from cli_resource_action_support import Desk
from cli_restore_support import Machine, plain_backup
from destroy_answers import EMPTY
from fake_transport import ScriptedTransport
from rental_fixtures import running
from restore_preflight_support import active_database, damage, fresh_unclear
from settle_attempt_support import status
from state_fixtures import bind
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.attempts import Attempt

OWN, LINKED = "DELETE FROM instance_terms", "DELETE FROM volume_terms"


def _unclear(folder: Path, sql: str) -> tuple[Attempt, str]:
    with fresh_unclear(folder) as (execution, _):
        sent = execution.attempt
    damage(active_database(folder / "state"), sql)
    machine = Machine(folder, proof=ACCOUNT)
    result = machine.run("--from", str(plain_backup(folder)))
    assert (result.exit_code, machine.asked) == (1, 0), result.stderr
    assert "preserves this evidence" not in result.stderr
    return sent, result.stderr


def test_a_creation_without_its_own_terms_names_no_command(tmp_path: Path) -> None:
    sent, said = _unclear(tmp_path, OWN)
    assert f"instance whose name or label ends in _{sent.attempt_id[-8:]}" in said
    assert "Vast console" in said
    assert "cannot release this creation" in said
    assert "forget --" not in said


def test_a_volume_creation_without_its_terms_names_no_command(tmp_path: Path) -> None:
    bound = bind(tmp_path)
    with running(bound, FRESH) as execution:
        execution.unclear()
        sent = execution.attempt
    damage(active_database(bound.root), "DELETE FROM volume_terms")
    machine = Machine(tmp_path, proof=ACCOUNT)
    result = machine.run("--from", str(plain_backup(tmp_path)))
    assert (result.exit_code, machine.asked) == (1, 0), result.stderr
    ending = sent.attempt_id[-8:]
    assert f"volume whose name or label ends in _{ending}" in result.stderr
    assert "cannot release this creation" in result.stderr
    assert "forget --" not in result.stderr
    desk = Desk(tmp_path, bound.root, ScriptedTransport([]), ACCOUNT, ["yes"])
    done = desk.invoke(forget_command, "--rental-attempt", sent.attempt_id)
    assert done.exit_code == 1, done.stdout
    assert desk.prompts == []


def test_a_creation_without_its_volume_terms_can_be_released(tmp_path: Path) -> None:
    sent, said = _unclear(tmp_path, LINKED)
    assert f"compute-ops forget --rental-attempt {sent.attempt_id}" in said
    wire = ScriptedTransport([EMPTY, EMPTY, EMPTY, EMPTY])
    desk = Desk(tmp_path, tmp_path / "state", wire, ACCOUNT, ["yes"])
    done = desk.invoke(forget_command, "--rental-attempt", sent.attempt_id)
    assert done.exit_code == 0, done.stderr
    assert status(tmp_path / "state", sent.attempt_id) is AttemptStatus.RELEASED
