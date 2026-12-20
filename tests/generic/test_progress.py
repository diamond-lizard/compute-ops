"""Tests for saying, periodically, that something slow is still working."""

import io
import re
import time

from fake_terminal import FakeTerminal

from compute_ops.core.progress import elapsed_progress, waiting_progress
from compute_ops.core.progress_preference import ProgressPreference, is_enabled

# tqdm redraws at most ten times a second, so a test that wants to see an
# updated bar must let that interval pass rather than assume an instant redraw.
REDRAW_INTERVAL = 0.2


def test_progress_is_drawn_where_a_person_is_watching() -> None:
    terminal = FakeTerminal()
    preference = ProgressPreference(stream=terminal)
    with waiting_progress("waiting for SSH", preference, 300.0) as advance:
        advance(30.0)
    assert "waiting for SSH" in terminal.getvalue()


def test_a_bounded_wait_is_shown_against_its_bound() -> None:
    terminal = FakeTerminal()
    preference = ProgressPreference(stream=terminal)
    with waiting_progress("waiting for SSH", preference, 300.0) as advance:
        time.sleep(REDRAW_INTERVAL)
        advance(150.0)
        drawn = terminal.getvalue()
    assert "50%" in drawn
    # The elapsed/total/rate tail is gone on purpose: seconds against seconds
    # say nothing, so this line ends at the wait's remaining time alone.
    assert "/300" not in drawn
    assert "[" not in drawn
    assert "s/s" not in drawn
    assert re.search(r"\b\d{2}:\d{2}\b", drawn), drawn


def test_an_unbounded_wait_says_what_it_waits_for_without_inventing_a_bound() -> None:
    terminal = FakeTerminal()
    preference = ProgressPreference(stream=terminal)
    with elapsed_progress("building the environment", preference) as advance:
        advance(1.0)
    drawn = terminal.getvalue()
    assert "building the environment" in drawn
    assert "%" not in drawn


def test_nothing_is_drawn_when_nobody_is_watching() -> None:
    captured = io.StringIO()
    preference = ProgressPreference(stream=captured)
    assert is_enabled(preference) is False
    with waiting_progress("waiting for SSH", preference, 300.0) as advance:
        advance(150.0)
    assert captured.getvalue() == ""


def test_nothing_is_drawn_when_structured_output_was_asked_for() -> None:
    terminal = FakeTerminal()
    preference = ProgressPreference(structured_output=True, stream=terminal)
    assert is_enabled(preference) is False
    with waiting_progress("waiting for SSH", preference, 300.0) as advance:
        advance(150.0)
    assert terminal.getvalue() == ""


def test_nothing_is_drawn_when_the_operator_switched_it_off() -> None:
    terminal = FakeTerminal()
    preference = ProgressPreference(wanted=False, stream=terminal)
    assert is_enabled(preference) is False
    with waiting_progress("waiting for SSH", preference, 300.0) as advance:
        advance(150.0)
    assert terminal.getvalue() == ""
