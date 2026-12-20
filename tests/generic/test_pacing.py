"""Tests for the deliberate spacing between repeated status checks."""

from compute_ops.core.pacing import Pacer, remaining_delay


class FakeClock:
    """A clock that only moves when a test says so, and a sleep that moves it."""

    def __init__(self) -> None:
        """Start at an arbitrary moment, with nothing slept through yet."""
        self.now = 100.0
        self.slept: list[float] = []

    def read(self) -> float:
        """Return the current moment."""
        return self.now

    def sleep(self, seconds: float) -> None:
        """Record a wait, and move time forward by exactly that much."""
        self.slept.append(seconds)
        self.now += seconds


def test_the_first_check_waits_for_nothing() -> None:
    clock = FakeClock()
    Pacer(10.0, clock.sleep, clock.read).wait()
    assert clock.slept == []


def test_a_second_check_waits_out_the_rest_of_the_interval() -> None:
    clock = FakeClock()
    pacer = Pacer(10.0, clock.sleep, clock.read)
    pacer.wait()
    clock.now += 4.0
    pacer.wait()
    assert clock.slept == [6.0]


def test_a_check_made_after_the_interval_has_passed_waits_no_longer() -> None:
    clock = FakeClock()
    pacer = Pacer(10.0, clock.sleep, clock.read)
    pacer.wait()
    clock.now += 30.0
    pacer.wait()
    assert clock.slept == []


def test_the_remaining_delay_never_goes_negative() -> None:
    assert remaining_delay(None, 100.0, 10.0) == 0.0
    assert remaining_delay(100.0, 105.0, 10.0) == 5.0
    assert remaining_delay(100.0, 200.0, 10.0) == 0.0
