#!/usr/bin/env python3
# Imported after an acknowledged instance delete: wait, then read the listing.
"""Read the complete listing within the recorded budget; nothing is sent here."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_resume_results import what
from compute_ops.core.progress import waiting_progress
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.stderr_line import warn_on_stderr

if TYPE_CHECKING:
    from collections.abc import Callable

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


def _reads(
    read: Callable[[], Presence],
    budget: DeleteBudget,
    sleep: Callable[[float], None],
    advance: Advance,
) -> Listed:
    seen, found = Presence.UNKNOWN, Presence.UNKNOWN
    for _ in range(budget.max_tries):
        sleep(budget.wait_s)
        advance(budget.wait_s)
        found = read()
        if found is Presence.ABSENT:
            return Listed(found, latest=True)
        seen = found if found is Presence.LIVE else seen
    return Listed(seen, latest=found is not Presence.UNKNOWN)


def listed_until_gone(
    target: Target,
    read: Callable[[], Presence],
    budget: DeleteBudget,
    sleep: Callable[[float], None],
    preference: ProgressPreference | None = None,
) -> Listed:
    """Wait, then read, up to the recorded limit; stop at the first absence.

    The acknowledgement must be saved already. Says so once, on standard error,
    and shows the waiting against its bound where someone watches.
    """
    shown = ProgressPreference() if preference is None else preference
    longest = budget.max_tries * budget.wait_s
    notice = (
        f"The delete of {what(target)} was acknowledged and saved. Checking that "
        f"the listing omits it, waiting at most {longest} seconds."
    )
    warn_on_stderr(notice, shown.stream)
    label = f"Waiting for {what(target)} to leave the listing"
    with waiting_progress(label, shown, max(longest, 1)) as advance:
        return _reads(read, budget, sleep, advance)
