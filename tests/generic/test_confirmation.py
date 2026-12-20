"""Tests for confirming something that costs money or destroys work."""

import io
from typing import TYPE_CHECKING

import pytest
from fake_terminal import FakeTerminal, unexpected_prompt

from compute_ops.core.confirmation import (
    Confirmation,
    ConfirmationRequiredError,
    confirmed,
)

if TYPE_CHECKING:
    from collections.abc import Callable


def replying(answer: str) -> Callable[[str], str]:
    """Return an asker that always gives one particular answer."""
    return lambda _: answer


def test_confirmation_given_in_advance_needs_nobody_present() -> None:
    assert confirmed(
        "rent something",
        "summary",
        Confirmation(
            given_in_advance=True, ask=unexpected_prompt, output=io.StringIO()
        ),
    )


def test_what_was_agreed_to_is_shown_even_when_nobody_is_asked() -> None:
    shown = io.StringIO()
    confirmed(
        "rent something",
        "the whole summary",
        Confirmation(given_in_advance=True, output=shown),
    )
    assert "the whole summary" in shown.getvalue()


def test_a_terminal_is_asked_and_anything_but_yes_stops_it() -> None:
    terminal = FakeTerminal()
    for answer, expected in (("yes", True), ("y", True), ("", False), ("no", False)):
        asking = Confirmation(
            ask=replying(answer),
            output=io.StringIO(),
            input_stream=terminal,
        )
        assert confirmed("rent something", "summary", asking) is expected


def test_nobody_to_ask_and_nothing_agreed_in_advance_is_a_refusal() -> None:
    with pytest.raises(ConfirmationRequiredError, match="in advance"):
        confirmed(
            "rent something",
            "summary",
            Confirmation(
                ask=unexpected_prompt, output=io.StringIO(), input_stream=io.StringIO()
            ),
        )
