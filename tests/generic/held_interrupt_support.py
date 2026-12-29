#!/usr/bin/env python3
# Imported by the held Ctrl-C tests: press a real SIGINT as a step is reached.
"""The steps and the lines said are noted in one list, in the order they happen."""

import signal
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable

BOTH: Final = [("instance", "4242"), ("volume", "0011")]
STEPS: Final = ["account check", "delete instance", "listing wait"]
NOTED: Final = (
    "\nCtrl-C noted: the deletion continues. Press Ctrl-C again to stop it; "
    "what is not yet deleted may then keep billing."
)
CONTINUES: Final = (
    "\nCtrl-C noted: the cleanup continues. Press Ctrl-C again to stop it; "
    "the rental may then keep billing."
)


def press() -> None:
    """Send SIGINT, but never to Python's handler: that would stop the runner."""
    assert signal.getsignal(signal.SIGINT) is not signal.default_int_handler
    signal.raise_signal(signal.SIGINT)


@dataclass
class Steps:
    """Press the given number of times the first time a named step is reached."""

    presses: dict[str, int] = field(default_factory=dict)
    seen: list[str] = field(default_factory=list)
    send: Callable[[], None] = press

    def reached(self, step: str) -> None:
        """Note the step, then press as scripted for it."""
        self.seen.append(step)
        for _ in range(self.presses.pop(step, 0)):
            self.send()
