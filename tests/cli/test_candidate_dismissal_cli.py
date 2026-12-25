#!/usr/bin/env python3
# Check the forget command dismisses a candidate only on an answer, make pytest.
"""Real state and command; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from candidate_release_support import with_candidate
from cli_resource_action_support import Desk
from destroy_answers import EMPTY
from fake_transport import ScriptedTransport, ok
from settle_attempt_support import status
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.core.state.attempts import AttemptStatus

if TYPE_CHECKING:
    from pathlib import Path

    from fake_transport import Answer

FOREIGN = ok('{"instances": {"id": 77, "label": "foreign_label"}}')
BLANK = ok('{"instances": {"id": 77}}')
BROKEN = ok('{"instances": 5}')
ONLY_BLANK = ok('{"instances": [{"id": 77}], "total_instances": 1, "next_token": null}')


@pytest.mark.parametrize(
    ("listing", "read", "known"),
    [
        (EMPTY, FOREIGN, "live with a different label"),
        (ONLY_BLANK, BLANK, "live with no label"),
        (EMPTY, BROKEN, "could not be read"),
    ],
)
def test_a_yes_at_the_terminal_dismisses_and_releases(
    tmp_path: Path, listing: Answer, read: Answer, known: str
) -> None:
    bound, attempt = with_candidate(tmp_path)
    wire = ScriptedTransport([listing, read, listing, listing, read, listing])
    at = Desk(tmp_path, bound.root, wire, ACCOUNT, ["yes"])
    done = at.invoke(forget_command, "--rental-attempt", attempt.attempt_id)
    assert done.exit_code == 0, done.stderr
    assert known in done.stderr
    assert "does not belong to this rental" in done.stderr
    assert "foreign_label" not in done.stderr
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.RELEASED


@pytest.mark.parametrize("replies", [["no"], []])
def test_without_a_yes_nothing_is_released(tmp_path: Path, replies: list[str]) -> None:
    bound, attempt = with_candidate(tmp_path)
    wire = ScriptedTransport([EMPTY, FOREIGN, EMPTY])
    at = Desk(tmp_path, bound.root, wire, ACCOUNT, list(replies))
    done = at.invoke(forget_command, "--rental-attempt", attempt.attempt_id)
    assert done.exit_code != 0
    assert len(at.prompts) == 1
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR
