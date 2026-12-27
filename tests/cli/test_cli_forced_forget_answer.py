#!/usr/bin/env python3
# Check what refuses after the forced question, and what is not recorded as gone.
"""Real commands and state; only the wire and the operator are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import refusal
from cli_forced_forget_damage import wrong_key
from cli_forced_forget_support import (
    UNREADABLE,
    force,
    label,
    left,
    listed,
    operator,
    recorded_instance,
)
from destroy_answers import EMPTY

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from fake_transport import Answer

    from compute_ops.providers.base.verified_account import VerifiedAccount

FORCED = ("--instance", "vast:9", "--force")


@pytest.mark.parametrize("after", [listed(9, "x"), UNREADABLE], ids=["listed", "lost"])
def test_a_new_listing_problem_after_the_answer_refuses(
    tmp_path: Path, after: Answer
) -> None:
    at = operator(recorded_instance(tmp_path), tmp_path, EMPTY, after)
    assert "changed for the worse" in refusal(at, forget_command, *FORCED)


def test_a_listed_instance_is_never_recorded_as_gone(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path, listed(9, label(place)), EMPTY)
    done = force(at)
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert left(place.access.root)["attempts"] == [("9", 0, "confirmed")]


def test_a_restricted_key_records_nothing_as_gone(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path)
    at.proof = replace(place.bound.account, sees_every_instance=False)
    done = force(at)
    assert done.exit_code == 0, (done.stderr, done.exception)
    assert left(place.access.root)["attempts"] == [("9", 0, "confirmed")]


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        (
            lambda account: replace(account, account_id="other"),
            "account changed since you answered",
        ),
        (
            lambda account: replace(account, sees_every_instance=False),
            "not shown to see every instance",
        ),
    ],
)
def test_the_account_is_verified_again(
    tmp_path: Path,
    changed: Callable[[VerifiedAccount], VerifiedAccount],
    expected: str,
) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path)

    def during() -> None:
        at.proof = changed(place.bound.account)

    at.during = during
    done = at.invoke(forget_command, *FORCED)
    assert done.exit_code == 1, done.stdout
    assert expected in done.stderr
    assert left(place.access.root)["records"] == [("instance", "9")]


def test_records_changed_after_the_answer_refuse(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path)
    at.during = lambda: wrong_key(place.access.root)
    done = at.invoke(forget_command, *FORCED)
    assert done.exit_code == 1, done.stdout
    assert "Local state changed since you answered" in done.stderr
    assert left(place.access.root)["keys"] == [("8", "active")]
    assert left(place.access.root)["records"] == [("instance", "9")]
