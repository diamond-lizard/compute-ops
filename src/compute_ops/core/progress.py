"""Show elapsed time for open-ended operations and progress against known bounds.

A readiness timeout or a known download size gives the operator a way to
judge how much work remains. Keep progress bars off Ansible subprocesses:
redrawing over their streaming output would corrupt both displays.
"""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

from tqdm import tqdm

from compute_ops.core.progress_preference import (
    ProgressPreference,
    destination,
    is_enabled,
)
from compute_ops.core.quiet_stream import QuietStream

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
    stream = destination(preference)
    with tqdm(
        desc=description,
        total=total,
        disable=not is_enabled(preference),
        file=None if stream is None else QuietStream(stream),
        unit=unit,
        unit_scale=scale_unit,
        leave=False,
        dynamic_ncols=True,  # the wrapped stream is not recognised by identity
        bar_format=bar_format,
    ) as bar:

        def advance(amount: float = 1.0) -> None:
            """Record that this much more of the operation has happened."""
            bar.update(amount)

        yield advance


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
