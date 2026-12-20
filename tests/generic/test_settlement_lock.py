#!/usr/bin/env python3
# Exercise only post-answer contention waits with make pytest.
"""Reacquiring a writer does not revive old facts or retry a settlement."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

import pytest
from fake_waiting import FakeClock, instant_waiting

from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.settlement_lock import settlement_writer
from compute_ops.core.waiting import Waiting

if TYPE_CHECKING:
    from pathlib import Path


class _ReleaseClock(FakeClock):
    """Let the competing owner finish at a controlled point during a wait."""

    def __init__(self, stack: ExitStack, *, oversleep: bool = False) -> None:
        """Keep the other writer's scope until the first sleep."""
        super().__init__()
        self.stack = stack
        self.oversleep = oversleep

    def sleep(self, seconds: float) -> None:
        """Release the writer and optionally wake after the original deadline."""
        self.stack.close()
        super().sleep(seconds + 30 if self.oversleep else seconds)


def test_timeout_leaves_the_existing_writer_in_control(tmp_path: Path) -> None:
    clock = FakeClock()
    waiting = instant_waiting(clock, timeout=12)
    with writer(tmp_path, create=True) as owner:
        with (
            pytest.raises(WriterBusyError, match="settlement"),
            settlement_writer(tmp_path, waiting),
        ):
            pytest.fail("timeout must not settle an attempt")
        assert clock.slept == [10, 2]
        owner.require_root(tmp_path)


def test_waking_after_deadline_does_not_authorise_settlement(tmp_path: Path) -> None:
    with ExitStack() as stack:
        stack.enter_context(writer(tmp_path, create=True))
        clock = _ReleaseClock(stack, oversleep=True)
        waiting = instant_waiting(clock, timeout=12)
        with (
            pytest.raises(WriterBusyError, match="settlement"),
            settlement_writer(tmp_path, waiting),
        ):
            pytest.fail("late acquisition must fail even though W is now available")
    assert len(clock.slept) == 1


def test_reacquisition_is_fresh_and_body_is_never_retried(tmp_path: Path) -> None:
    with ExitStack() as stack:
        first = stack.enter_context(writer(tmp_path, create=True))
        clock = _ReleaseClock(stack)
        waiting = instant_waiting(clock)
        message = "busy inside settlement"
        with settlement_writer(tmp_path, waiting) as current:
            current.require_root(tmp_path)
            assert current is not first
        with pytest.raises(StateError, match="expired"):
            first.require_root(tmp_path)
    with (
        pytest.raises(WriterBusyError, match=message),
        settlement_writer(tmp_path, waiting),
    ):
        raise WriterBusyError(message)
    assert clock.slept == [10]


def test_layout_error_is_not_contention(tmp_path: Path) -> None:
    clock = FakeClock()
    waiting = instant_waiting(clock)
    with (
        pytest.raises(StateError, match="Missing"),
        settlement_writer(tmp_path, waiting),
    ):
        pytest.fail("a missing writer lock cannot settle an attempt")
    assert not clock.slept


@pytest.mark.parametrize("duration", [0.0, -1.0, float("inf"), float("nan")])
def test_invalid_settlement_deadline(tmp_path: Path, duration: float) -> None:
    waiting = Waiting(timeout_seconds=duration, interval_seconds=1)
    with (
        pytest.raises(ValueError, match="positive"),
        settlement_writer(tmp_path, waiting),
    ):
        pytest.fail("invalid waits must fail before opening state")
