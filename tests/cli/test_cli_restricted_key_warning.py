#!/usr/bin/env python3
# Check the destroy and forget commands warn that a restricted key hides resources.
"""Real commands and state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from candidate_release_support import with_candidate
from cli_resource_action_destroy_support import DESTROY, desk
from cli_resource_action_support import Desk
from destroy_answers import DELETED, EMPTY, GONE, LISTING, LIVE
from destroy_gone_support import interrupted
from destroy_records import instance
from destroy_support import site
from fake_transport import ScriptedTransport, ok
from settle_attempt_support import pending
from state_support import ACCOUNT

from compute_ops.cli.resource_action_forget import forget_command
from compute_ops.providers.base.verified_account import RESTRICTED_KEY_WARNING

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import click
    from destroy_support import Site

    from compute_ops.cli.resource_action_host import ResourceHost

    type Build = Callable[[Callable[[], ResourceHost]], click.Command]

FOREIGN = ok('{"instances": {"id": 77, "label": "foreign_label"}}')


def _declined(at: Desk, phrase: str, build: Build, *args: str) -> None:
    """Answer no, so that only the question can be the source of the warning."""
    at.replies = ["no"]
    done = at.invoke(build, *args)
    assert done.exit_code == 1, done.output
    assert len(at.prompts) == 1
    assert phrase in done.stderr
    assert done.stderr.count(RESTRICTED_KEY_WARNING) == 1


def _acknowledged(place: Site, folder: Path) -> None:
    instance(place)
    at = desk(place, folder, LIVE, LIVE, DELETED, LISTING, LISTING)
    assert at.invoke(DESTROY, "vast:9", "--yes").exit_code == 1


@pytest.mark.parametrize(
    ("left", "phrase"),
    [
        (lambda place, _: interrupted(place), "closes the deletion left pending"),
        (_acknowledged, "acknowledged an earlier delete"),
    ],
)
def test_the_question_closing_a_deletion_warns(
    tmp_path: Path, left: Callable[[Site, Path], None], phrase: str
) -> None:
    place = site(tmp_path / "s")
    left(place, tmp_path)
    _declined(desk(place, tmp_path, GONE, EMPTY), phrase, DESTROY, "vast:9")


def test_an_unlisted_instance_is_refused_with_the_warning(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    at = desk(place, tmp_path, GONE)
    done = at.invoke(DESTROY, "vast:9")
    assert (done.exit_code, at.prompts) == (1, [])
    assert "nothing was sent and nothing changed" in done.stderr
    assert RESTRICTED_KEY_WARNING in done.stderr


@pytest.mark.parametrize("unseen", [False, True])
def test_the_question_forgetting_an_instance_warns(
    tmp_path: Path, *, unseen: bool
) -> None:
    place = site(tmp_path / "s")
    instance(place, unseen=unseen)
    phrase = "has never shown" if unseen else "reconcile stops reporting them"
    at = desk(place, tmp_path, EMPTY)
    _declined(at, phrase, forget_command, "--instance", "vast:9")


@pytest.mark.parametrize("dismissing", [False, True])
def test_the_question_releasing_an_attempt_warns(
    tmp_path: Path, *, dismissing: bool
) -> None:
    phrase, answers = "lists no such instance now", [EMPTY, EMPTY]
    if dismissing:
        phrase, answers = "does not belong to this rental", [EMPTY, FOREIGN, EMPTY]
    bound, attempt = (with_candidate if dismissing else pending)(tmp_path)
    at = Desk(tmp_path, bound.root, ScriptedTransport(answers), ACCOUNT)
    _declined(at, phrase, forget_command, "--rental-attempt", attempt.attempt_id)
