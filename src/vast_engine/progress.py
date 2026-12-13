"""Saying, periodically, that something slow is still working.

Renting a machine by the second and then staring at a silent terminal, unable to
tell slow progress from a hang, is exactly what this avoids. Anything taking
more than a moment says what it is waiting for and how long it has been waiting.

Where a wait has a known bound --- a readiness timeout, a download of known
size --- it is shown against that bound rather than as an unquantified spinner.

It is never wrapped around an Ansible subprocess: Ansible streams its own task
output, and a redrawing progress line sharing that stream would corrupt both.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

from tqdm import tqdm

from vast_engine.progress_preference import ProgressPreference, destination, is_enabled

SECONDS = "s"
BYTES = "B"
STEPS = "it"

# Seconds tick one per second, so elapsed-slash-total tells a clock's tale;
# after the bar this wait shows only what it has left.
BOUNDED_WAIT_BAR = "{desc}: {percentage:3.0f}%|{bar}| {remaining}"

Advance = Callable[[float], None]
Progress = AbstractContextManager[Advance]


@contextmanager
def progress(  # noqa: PLR0913
    description: str,
    preference: ProgressPreference,
    total: float | None = None,
    unit: str = STEPS,
    *,
    scale_unit: bool = False,
    bar_format: str | None = None,
) -> Iterator[Advance]:
    """Show progress for one operation, yielding the means of advancing it.

    A total makes this a bar against that bound; without one it is an
    elapsed-time indicator naming what is being waited for.
    """
    bar = tqdm(
        desc=description,
        total=total,
        disable=not is_enabled(preference),
        file=destination(preference),
        unit=unit,
        unit_scale=scale_unit,
        leave=False,
        bar_format=bar_format,
    )

    def advance(amount: float = 1.0) -> None:
        """Record that this much more of the operation has happened."""
        bar.update(amount)

    try:
        yield advance
    finally:
        bar.close()


def waiting_progress(
    description: str,
    preference: ProgressPreference,
    timeout_seconds: float,
) -> Progress:
    """Show a bounded wait --- a readiness timeout --- against its own bound."""
    return progress(
        description,
        preference,
        total=timeout_seconds,
        unit=SECONDS,
        bar_format=BOUNDED_WAIT_BAR,
    )


def elapsed_progress(description: str, preference: ProgressPreference) -> Progress:
    """Show an unbounded wait as elapsed time, naming what is awaited."""
    return progress(description, preference, unit=SECONDS)


def download_progress(
    description: str,
    preference: ProgressPreference,
    total_bytes: float,
) -> Progress:
    """Show a download of known size against that size."""
    return progress(
        description,
        preference,
        total=total_bytes,
        unit=BYTES,
        scale_unit=True,
    )
