"""A clock and a pacing that let a bounded wait be tested in an instant."""

from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.waiting import Waiting


class FakeClock:
    """A clock that only moves when something waits on it."""

    def __init__(self) -> None:
        """Start at an arbitrary moment, having waited for nothing yet."""
        self.now = 1000.0
        self.slept: list[float] = []

    def read(self) -> float:
        """Return the current moment."""
        return self.now

    def sleep(self, seconds: float) -> None:
        """Record a wait and move time forward by exactly that much."""
        self.slept.append(seconds)
        self.now += seconds


def instant_waiting(clock: FakeClock, timeout: float = 60.0) -> Waiting:
    """Return a bounded wait that paces itself but never really waits."""
    return Waiting(
        timeout_seconds=timeout,
        interval_seconds=10.0,
        progress=ProgressPreference(wanted=False),
        clock=clock.read,
        sleep=clock.sleep,
    )
