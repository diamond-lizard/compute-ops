#!/usr/bin/env python3
# Check what the forced question warns of before anything is changed.
"""Real commands and state; only the wire and the operator are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from cli_damaged_records_support import refusal
from cli_forced_forget_support import (
    UNREADABLE,
    label,
    listed,
    operator,
    recorded_instance,
    requests,
)
from destroy_answers import EMPTY

from compute_ops.cli.resource_action_forget import forget_command

if TYPE_CHECKING:
    from pathlib import Path

    from cli_resource_action_support import Desk

FORCED = ("--instance", "vast:9", "--force")
BILLING = "An instance which still runs keeps billing and may go unnoticed."


def _asked(at: Desk) -> str:
    """Decline the forced question and return it."""
    said = refusal(at, forget_command, *FORCED)
    assert len(at.prompts) == 1
    assert "nothing was confirmed" in said
    return said


@pytest.mark.parametrize("reply", ["no", None])
def test_healthy_records_and_a_declined_answer(
    tmp_path: Path, reply: str | None
) -> None:
    at = operator(recorded_instance(tmp_path), tmp_path, EMPTY)
    at.replies = [] if reply is None else [reply]
    said = _asked(at)
    assert "Saved records of instance vast:9 name the same ID." in said
    assert BILLING in said
    assert "Warning:" not in said


def test_the_question_warns_of_a_listed_instance(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path, listed(9, label(place)), reply="no")
    said = _asked(at)
    assert f"Vast lists label {label(place)}, vast:9." in said


def test_the_label_alone_is_found_under_another_id(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path)
    at = operator(place, tmp_path, listed(55, label(place)), reply="no")
    assert f"Vast lists label {label(place)}." in _asked(at)


def test_the_question_warns_of_an_unreadable_listing(tmp_path: Path) -> None:
    at = operator(recorded_instance(tmp_path), tmp_path, UNREADABLE, reply="no")
    assert "could not be read completely" in _asked(at)


def test_the_question_warns_of_a_never_shown_one_and_the_key(tmp_path: Path) -> None:
    place = recorded_instance(tmp_path, unseen=True)
    at = operator(place, tmp_path, EMPTY, reply="no")
    at.proof = replace(place.bound.account, sees_every_instance=False)
    said = _asked(at)
    assert "The provider has never shown this instance." in said
    assert "was not shown to see every instance" in said


def test_no_terminal_refuses_before_anything_is_looked_up(tmp_path: Path) -> None:
    at = operator(recorded_instance(tmp_path), tmp_path)
    at.terminal = False
    said = refusal(at, forget_command, *FORCED)
    assert "interactive answer is needed" in said
    assert (at.prompts, requests(at)) == ([], [])
