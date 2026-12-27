#!/usr/bin/env python3
# Check the readiness wait narrates what vast.ai reports.
"""Tests for how a readiness wait narrates what vast.ai reports."""

import pytest
from fake_ssh import ScriptedSsh, unreachable
from fake_terminal import FakeTerminal
from fake_waiting import FakeClock, instant_waiting
from readiness_support import (
    access_to,
    account,
    account_reports,
    narrated,
)
from unheeded_support import unheeded

from compute_ops.core.ssh_errors import InstanceNeverReadyError
from compute_ops.providers.vast.readiness import wait_until_ready


def test_a_state_not_named_as_failed_is_waited_out_to_its_bound() -> None:
    clock = FakeClock()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError, match="Connection refused"):
        wait_until_ready(
            account("stopped"), access_to(transport), instant_waiting(clock), unheeded
        )
    assert clock.slept, "the wait must run its course rather than quit early"
    assert len(clock.slept) == 6


def test_every_changed_report_is_narrated_exactly_once() -> None:
    clock, terminal = FakeClock(), FakeTerminal()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account_reports(
                ("creating", "5c32499a: Pulling fs layer"),
                ("loading", "5c32499a: Pulling fs layer"),
                ("loading", "5c32499a: Pulling fs layer"),
            ),
            access_to(transport),
            narrated(clock, terminal, 30.0),
            unheeded,
        )
    drawn = terminal.getvalue()
    assert "[00:00 / 00:30] creating > 5c32499a: Pulling fs layer" in drawn
    assert "[00:10 / 00:30] loading > 5c32499a: Pulling fs layer" in drawn
    assert drawn.count("loading >") == 1


def test_an_unchanged_report_prints_no_new_line() -> None:
    clock, terminal = FakeClock(), FakeTerminal()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account("running", answers=3),
            access_to(transport),
            narrated(clock, terminal, 30.0),
            unheeded,
        )
    assert terminal.getvalue().count("] running") == 1
    assert "no change" not in terminal.getvalue()


def test_narration_pairs_the_state_with_its_diary_line() -> None:
    clock, terminal = FakeClock(), FakeTerminal()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account_reports(("loading", "5c32499a: Pulling fs layer")),
            access_to(transport),
            narrated(clock, terminal, 10.0),
            unheeded,
        )
    assert "[00:00 / 00:10] loading > 5c32499a: Pulling fs layer" in terminal.getvalue()


def test_a_stale_report_heartbeats_after_a_minute() -> None:
    clock, terminal = FakeClock(), FakeTerminal()
    transport = ScriptedSsh([unreachable()])
    with pytest.raises(InstanceNeverReadyError):
        wait_until_ready(
            account("running", answers=7),
            access_to(transport),
            narrated(clock, terminal, 70.0),
            unheeded,
        )
    drawn = terminal.getvalue()
    assert drawn.count("] running") == 1
    assert "[01:00 / 01:10] no change" in drawn
    assert drawn.count("no change") == 1
