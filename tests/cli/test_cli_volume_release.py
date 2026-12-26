#!/usr/bin/env python3
# Check forget --rental-attempt over an unclear volume creation with make pytest.
"""Real rental state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from attempt_support import FRESH
from cli_resource_action_support import Desk
from cli_restore_support import Machine, plain_backup
from fake_transport import ScriptedTransport
from rental_fixtures import running
from settle_attempt_support import status
from state_fixtures import bind
from state_support import ACCOUNT
from volume_release_support import listing

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer

    from compute_ops.core.state.attempts import Attempt

UNREAD = "The volume listing could not be read completely"


def _unclear(folder: Path) -> tuple[Path, Attempt]:
    bound = bind(folder)
    with running(bound, FRESH) as execution:
        execution.unclear()
        return bound.root, execution.attempt


def _forget(
    folder: Path, root: Path, attempt: Attempt, *answers: Answer, terminal: bool = True
) -> tuple[int, str, str, int]:
    wire = ScriptedTransport(answers)
    desk = Desk(folder, root, wire, ACCOUNT, ["yes"])
    desk.terminal = terminal
    done = desk.invoke(forget_command, "--rental-attempt", attempt.attempt_id)
    return done.exit_code, done.stdout, done.stderr, len(wire.requests)


def test_a_release_through_the_command_lets_a_restore_proceed(tmp_path: Path) -> None:
    root, attempt = _unclear(tmp_path)
    machine = Machine(tmp_path, proof=ACCOUNT)
    assert machine.root == root
    backup = str(plain_backup(tmp_path))
    before = machine.run("--from", backup)
    assert before.exit_code == 1
    assert f"forget --rental-attempt {attempt.attempt_id}" in before.stderr
    code, out, err, sent = _forget(tmp_path, root, attempt, listing(), listing())
    assert (code, sent) == (0, 2), err
    assert "may still succeed later and bill" in out
    assert status(root, attempt.attempt_id) is AttemptStatus.RELEASED
    after = machine.run("--from", backup)
    assert attempt.attempt_id not in after.stderr
    assert after.exit_code == 5, after.stderr


@pytest.mark.parametrize(
    ("terminal", "answers", "message", "reads"),
    [
        (False, (), "interactive", 0),
        (True, (listing(next_token="more"),), UNREAD, 1),
    ],
    ids=["no-terminal", "incomplete-listing"],
)
def test_the_command_refuses_and_keeps_the_attempt(
    tmp_path: Path,
    *,
    terminal: bool,
    answers: tuple[Answer, ...],
    message: str,
    reads: int,
) -> None:
    root, attempt = _unclear(tmp_path)
    code, out, err, sent = _forget(tmp_path, root, attempt, *answers, terminal=terminal)
    assert (code, out, sent) == (1, "", reads)
    assert message in err
    assert status(root, attempt.attempt_id) is AttemptStatus.UNCLEAR
