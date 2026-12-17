"""Deliberately spacing out repeated checks against vast.ai or an instance.

This is not backoff. Backoff reacts to a rate limit that has already happened;
this simply declines to ask again too soon, so that the rate limit is less
likely to be provoked in the first place. The two are configured separately
because they answer different questions: how patiently to recover, and how
often it is polite to ask.
"""

import time
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable


class Pacer:
    """Holds a repeated check back until a minimum interval has passed.

    One of these belongs to one polling loop. It carries state --- when it was
    last used --- so it is constructed where it is needed rather than shared.
    """

    _last_check: float | None

    def __init__(
        self,
        minimum_interval_seconds: float,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Store the interval to keep, and the means of waiting and timing.

        The clock is monotonic, so a system clock adjusted mid-wait cannot make
        an interval appear to have already elapsed.
        """
        self._minimum_interval_seconds = minimum_interval_seconds
        self._sleep = sleep
        self._clock = clock
        self._last_check = None

    def wait(self) -> None:
        """Wait out whatever is left of the interval, then start a new one."""
        delay = remaining_delay(
            self._last_check,
            self._clock(),
            self._minimum_interval_seconds,
        )
        if delay > 0:
            self._sleep(delay)
        self._last_check = self._clock()


def remaining_delay(last_check: float | None, now: float, minimum: float) -> float:
    """Return how much of the minimum interval is still to run.

    A first check waits for nothing: pacing exists to space out repetition, not
    to delay the first question.
    """
    if last_check is None:
        return 0.0
    return max(0.0, minimum - (now - last_check))
