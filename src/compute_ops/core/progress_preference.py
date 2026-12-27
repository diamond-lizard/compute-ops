"""Whether progress display is wanted at all, and where it may be written.

Kept apart from the drawing itself so that the decision --- which is about the
operator, the terminal, and what standard output is being used for --- can be
made and tested without anything being drawn.
"""

import sys
from dataclasses import dataclass
from typing import TextIO


@dataclass(frozen=True)
class ProgressPreference:
    """What the operator and the environment allow of progress display."""

    wanted: bool = True
    structured_output: bool = False
    stream: TextIO | None = None


def destination(preference: ProgressPreference) -> TextIO | None:
    """Return where progress goes: standard error unless a stream was given.

    Never standard output, which may be carrying structured data meant for
    another program; the two must never interleave. None when no stream was
    given and the process was started with standard error closed.
    """
    return preference.stream if preference.stream is not None else sys.stderr


def is_enabled(preference: ProgressPreference) -> bool:
    """Return whether progress should actually be drawn.

    Silent when the operator switched it off, when structured output was asked
    for, and when nothing is watching --- so output captured by another program
    is never filled with redrawn progress lines.
    """
    if not preference.wanted or preference.structured_output:
        return False
    stream = destination(preference)
    try:
        return stream is not None and stream.isatty()
    except OSError, ValueError:  # a closed or broken stream has no watcher
        return False
