"""Telling the operator that a retry is happening, as it happens.

A long wait between attempts must never look like a hung program. Every retry
therefore announces itself on standard error --- what was being attempted, which
attempt this is, why the last one failed, and how long the wait will be --- so
that slow recovery is plainly distinguishable from a stall.

Standard error, never standard output, because standard output may be carrying
structured data meant for another program.
"""

from dataclasses import dataclass
from typing import TextIO

from compute_ops.core.stderr_line import warn_on_stderr


@dataclass(frozen=True)
class RetryNotice:
    """One retry about to happen, described in terms fit to be printed."""

    description: str
    attempt: int
    max_attempts: int
    delay_seconds: float
    reason: str
    detail: str


def format_notice(notice: RetryNotice) -> str:
    """Return the one line an operator sees for a coming retry."""
    return (
        f"retrying to {notice.description}: attempt {notice.attempt} of "
        f"{notice.max_attempts} hit a {notice.reason} ({notice.detail}); "
        f"waiting {notice.delay_seconds:g}s before trying again"
    )


def report_to_stderr(notice: RetryNotice, stream: TextIO | None = None) -> None:
    """Print a coming retry where diagnostics belong, and flush it at once.

    Flushing matters here: an unflushed notice about a wait would appear only
    after the wait it was meant to explain. Without a ``stream`` it goes to
    standard error, and a closed or unwritable one loses the line rather than
    failing the call being retried.
    """
    if stream is None:
        warn_on_stderr(format_notice(notice))
    else:
        print(format_notice(notice), file=stream, flush=True)
