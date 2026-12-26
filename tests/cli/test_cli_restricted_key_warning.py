#!/usr/bin/env python3
# Check what the destroy, forget and release commands say about the API key.
"""A key shown to see every instance is silent there; a volume text still warns."""

from typing import TYPE_CHECKING

import pytest
from cli_key_record_support import (
    closing_volume_question,
    forget_question,
    release_question,
)
from cli_key_warning_support import (
    CLOSINGS,
    closed_deletion,
    closing_question,
    told,
    unlisted_refusal,
)

if TYPE_CHECKING:
    from pathlib import Path

    from cli_key_warning_support import Leave


@pytest.mark.parametrize(("left", "phrase"), CLOSINGS)
def test_the_question_closing_a_deletion_says_nothing_of_the_key(
    tmp_path: Path, left: Leave, phrase: str
) -> None:
    text = closing_question(tmp_path, left, phrase, sighted=True)
    assert told(text) == (0, 0)


def test_a_closed_deletion_is_reported_without_a_key_sentence(tmp_path: Path) -> None:
    assert told(closed_deletion(tmp_path, sighted=True)) == (0, 0)


def test_an_unlisted_instance_is_refused_without_a_key_sentence(
    tmp_path: Path,
) -> None:
    assert told(unlisted_refusal(tmp_path, sighted=True)) == (0, 0)


@pytest.mark.parametrize("unseen", [False, True])
def test_the_question_forgetting_an_instance_says_nothing_of_the_key(
    tmp_path: Path, *, unseen: bool
) -> None:
    text = forget_question(tmp_path, unseen=unseen, sighted=True)
    assert told(text) == (0, 0)


@pytest.mark.parametrize("dismissing", [False, True])
def test_the_question_releasing_an_attempt_says_nothing_of_the_key(
    tmp_path: Path, *, dismissing: bool
) -> None:
    text = release_question(tmp_path, dismissing=dismissing, sighted=True)
    assert told(text) == (0, 0)


@pytest.mark.parametrize("sighted", [True, False])
def test_a_volume_question_warns_whatever_the_key(
    tmp_path: Path, *, sighted: bool
) -> None:
    assert told(closing_volume_question(tmp_path, sighted=sighted)) == (1, 0)
