#!/usr/bin/env python3
# Imported by the startup waits: one instance's progress, told as it changes.
"""One clock spans the endpoint wait and the SSH wait; nothing is decided here.

Lines go only where the caller's progress preference allows. What vast.ai says
is untrusted and is escaped. A line that cannot be written is dropped, because
narration must never fail a rental which is already being paid for.
"""

import math
from contextlib import suppress
from dataclasses import dataclass, field
from functools import partial
from typing import TYPE_CHECKING, Final

from compute_ops.core.progress_preference import destination, is_enabled
from compute_ops.core.reports.report_text import line_safe

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.progress_preference import ProgressPreference
    from compute_ops.core.waiting import Waiting

HEARTBEAT_SECONDS: Final = 60.0


@dataclass(slots=True)
class Narration:
    """What has been said about one instance's startup, and since when."""

    instance: str = ""
    started: float = 0.0
    limit: float = 0.0
    spoke: float = 0.0
    state: tuple[str, str] | None = None
    noted: set[str] = field(default_factory=set)

    def begin(self, instance: str, waiting: Waiting) -> None:
        """Start the clock and the limit for an instance not yet narrated."""
        if instance == self.instance:
            return
        self.instance, self.limit = instance, waiting.timeout_seconds
        self.started, self.state, self.noted = waiting.clock(), None, set()

    def follow(self, instance: str, waiting: Waiting) -> Callable[[str, str], None]:
        """Begin for an instance and return where its reports are to be told."""
        self.begin(instance, waiting)
        return partial(self.report, waiting)

    def report(self, waiting: Waiting, state: str, message: str) -> None:
        """Say a changed report, or once a minute that nothing has changed."""
        if (state, message) != self.state:
            self.state = (state, message)
            _say(self, waiting, _worded(state, message))
        elif waiting.clock() - self.spoke >= HEARTBEAT_SECONDS:
            _say(self, waiting, "no change")

    def note(self, waiting: Waiting, text: str) -> None:
        """Say one of this program's own remarks, once per instance."""
        if text not in self.noted:
            self.noted.add(text)
            _say(self, waiting, text)


def _worded(state: str, message: str) -> str:
    said = line_safe(state) or "no state yet"
    return f"{said} > {line_safe(message)}" if message else said


def _say(story: Narration, waiting: Waiting, text: str) -> None:
    story.spoke = waiting.clock()
    limit = mmss(math.ceil(story.limit))
    frame = f"{mmss(story.spoke - story.started)} / {limit}"
    narrate(waiting.progress, f"[{frame}] {text}")


def mmss(seconds: float) -> str:
    """Render a stretch of time as minutes and seconds."""
    minutes, whole_seconds = divmod(int(seconds), 60)
    return f"{minutes:02d}:{whole_seconds:02d}"


def narrate(preference: ProgressPreference, line: str) -> None:
    """Say one narration line aloud, but only where someone watches."""
    with suppress(OSError, ValueError):
        if is_enabled(preference):
            print(line.rstrip(), file=destination(preference), flush=True)
