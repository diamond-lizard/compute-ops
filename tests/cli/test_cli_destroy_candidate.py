#!/usr/bin/env python3
# Check destroying the unproven candidate of a create attempt which is still open.
"""Real commands and state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY, desk, sent
from cli_resource_action_support import Desk
from destroy_answers import DELETED, EMPTY, GONE, LIVE
from destroy_support import site
from fake_transport import ScriptedTransport
from operation_support import start, update
from settle_attempt_support import status
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.core.state.attempts import AttemptStatus, mark_unclear
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

OTHER = VerifiedAccount("vast", "0002:other", ACCOUNT.verified_at)


def candidate(folder: Path) -> tuple[Site, str]:
    """Leave an open attempt with the unproven candidate 9 saved."""
    place = site(folder / "s")
    with writer(place.access.root) as owner:
        attempt = start(owner)
    with writer(place.access.root) as owner, update(owner) as db:
        mark_unclear(db, ACCOUNT, attempt.attempt_id, 2, "9")
    return place, attempt.attempt_id


def untouched(at: Desk, attempt_id: str) -> None:
    """Nothing was sent and the attempt is still open."""
    assert sent(at) == []
    assert status(at.root, attempt_id) is AttemptStatus.UNCLEAR


def test_it_can_be_destroyed_and_then_released(tmp_path: Path) -> None:
    place, attempt_id = candidate(tmp_path)
    root = place.access.root
    at = desk(place, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, done.stderr
    assert sent(at) == ["/api/v0/instances/9/"]
    assert status(root, attempt_id) is AttemptStatus.UNCLEAR
    wire = ScriptedTransport([EMPTY, GONE, EMPTY, EMPTY, GONE, EMPTY])
    release = Desk(tmp_path, root, wire, ACCOUNT, ["yes"])
    done = release.invoke(forget_command, "--rental-attempt", attempt_id)
    assert done.exit_code == 0, done.stderr
    assert status(root, attempt_id) is AttemptStatus.RELEASED


def test_declining_sends_nothing(tmp_path: Path) -> None:
    place, attempt_id = candidate(tmp_path)
    at = desk(place, tmp_path, LIVE, LIVE)
    at.replies = ["no"]
    assert at.invoke(DESTROY, "vast:9").exit_code == 1
    assert len(at.prompts) == 1
    untouched(at, attempt_id)


def test_another_account_sends_nothing(tmp_path: Path) -> None:
    place, attempt_id = candidate(tmp_path)
    wire = ScriptedTransport([LIVE, LIVE])
    at = Desk(tmp_path, place.access.root, wire, OTHER)
    assert at.invoke(DESTROY, "vast:9", "--yes").exit_code == 1
    untouched(at, attempt_id)


def test_an_unlisted_one_sends_nothing(tmp_path: Path) -> None:
    place, attempt_id = candidate(tmp_path)
    at = desk(place, tmp_path, GONE, EMPTY, GONE, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1
    assert "not listed" in done.stderr
    untouched(at, attempt_id)
