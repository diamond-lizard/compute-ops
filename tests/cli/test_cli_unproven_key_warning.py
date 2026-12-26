#!/usr/bin/env python3
# Check what commands say and do with a key not shown to see every instance.
"""Nothing there is refused but renting; each text about an instance says so."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_key_record_support import forget_question, release_question
from cli_key_warning_support import (
    CLOSINGS,
    closed_deletion,
    closing_question,
    keyed,
    told,
    unlisted_refusal,
)
from cli_resource_action_destroy_support import DESTROY, sent
from cli_setup_support import Account, run, settings
from destroy_answers import DELETED, EMPTY, LIVE
from destroy_records import instance
from destroy_support import site

if TYPE_CHECKING:
    from pathlib import Path

    from cli_key_warning_support import Leave


@pytest.mark.parametrize(("left", "phrase"), CLOSINGS)
def test_the_question_closing_a_deletion_warns_once(
    tmp_path: Path, left: Leave, phrase: str
) -> None:
    text = closing_question(tmp_path, left, phrase, sighted=False)
    assert told(text) == (0, 1)


def test_a_closed_deletion_warns_in_the_question_and_in_the_report(
    tmp_path: Path,
) -> None:
    assert told(closed_deletion(tmp_path, sighted=False)) == (0, 2)


def test_an_unlisted_instance_is_refused_with_the_warning(tmp_path: Path) -> None:
    assert told(unlisted_refusal(tmp_path, sighted=False)) == (0, 1)


@pytest.mark.parametrize("unseen", [False, True])
def test_the_question_forgetting_an_instance_warns_once(
    tmp_path: Path, *, unseen: bool
) -> None:
    text = forget_question(tmp_path, unseen=unseen, sighted=False)
    assert told(text) == (0, 1)


@pytest.mark.parametrize("dismissing", [False, True])
def test_the_question_releasing_an_attempt_warns_once(
    tmp_path: Path, *, dismissing: bool
) -> None:
    text = release_question(tmp_path, dismissing=dismissing, sighted=False)
    assert told(text) == (0, 1)


def test_a_listed_instance_is_still_destroyed(tmp_path: Path) -> None:
    place = site(tmp_path / "s")
    instance(place)
    at = keyed(place, tmp_path, LIVE, LIVE, DELETED, EMPTY, sighted=False)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, done.stderr
    assert sent(at) == ["/api/v0/instances/9/"]


def test_setup_check_fails_the_owner_line_while_renting_is_refused(
    tmp_path: Path,
) -> None:
    path = tmp_path / "config.yml"
    path.write_text(json.dumps(settings(tmp_path)))
    account = Account()
    account.rights = "{}"
    done = run(path, account)
    owner = done.stdout.splitlines()[3]
    assert done.exit_code == 1
    assert owner.startswith("failed: vast account owner: renting is refused")
