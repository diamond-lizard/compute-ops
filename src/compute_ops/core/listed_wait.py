#!/usr/bin/env python3
# Imported after an acknowledged instance delete: wait, then read the listing.
"""Read the complete listing within the recorded budget; nothing is sent here."""

from dataclasses import dataclass
from itertools import chain, count, repeat
from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume_results import what
from compute_ops.core.progress import waiting_progress
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.stderr_line import warn_on_stderr

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.progress import Advance
    from compute_ops.core.state.deletion_types import DeleteBudget


@dataclass(frozen=True, slots=True)
class Pace:
    """How a resumed deletion waits, and how its waiting may be shown."""

    sleep: Callable[[float], None]
    progress: ProgressPreference | None = None


@dataclass(frozen=True, slots=True)
class Listed:
    """What the listings after an acknowledgement showed.

    ``seen`` is ABSENT once one omits the instance, else LIVE if any showed it,
    else UNKNOWN. ``latest`` says the last read could be completed.
    """

    seen: Presence
    latest: bool


def read_gaps(total: int) -> Iterator[int]:
    """Yield the wait before each listing read; together they are ``total``.

    Reads fall after 2, 5, 10, 20, 40, 60 and 90 seconds of waiting and then
    every 30 seconds, while that is before ``total``; the last one is at it.
    """
    done = 0
    for point in chain((2, 5, 10, 20, 40, 60), count(90, 30)):
        if point >= total:
            break
        yield point - done
        done = point
    yield total - done


def _reads(
    read: Callable[[], Presence],
    gaps: Iterable[int],
    sleep: Callable[[float], None],
    advance: Advance,
) -> Listed:
    seen, found = Presence.UNKNOWN, Presence.UNKNOWN
    for gap in gaps:
        sleep(gap)
        advance(gap)
        found = read()
        if found is Presence.ABSENT:
            return Listed(found, latest=True)
        seen = found if found is Presence.LIVE else seen
    return Listed(seen, latest=found is not Presence.UNKNOWN)


def listed_until_gone(  # noqa: PLR0913
    target: Target,
    read: Callable[[], Presence],
    budget: DeleteBudget,
    sleep: Callable[[float], None],
    preference: ProgressPreference | None = None,
    *,
    unseen_at_start: bool,
) -> Listed:
    """Wait and read until absent, at growing gaps or, if unseen, at each pause.

    For an unseen one the listing may be behind. Save the acknowledgement first.
    """
    shown = ProgressPreference() if preference is None else preference
    longest = budget.max_tries * budget.wait_s
    paced = repeat(budget.wait_s, budget.max_tries)
    gaps = paced if unseen_at_start else read_gaps(longest)
    notice = (
        f"The delete of {what(target)} was acknowledged and saved. Checking that "
        f"the listing omits it, waiting at most {longest} seconds."
    )
    warn_on_stderr(notice, shown.stream)
    label = f"Waiting for {what(target)} to leave the listing"
    with waiting_progress(label, shown, max(longest, 1)) as advance:
        return _reads(read, gaps, sleep, advance)
