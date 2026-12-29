#!/usr/bin/env python3
# Imported by a failed rental's cleanup: keep the first Ctrl-C from stopping it.
"""Only Python's default SIGINT handler is replaced, and only in the main thread."""

import signal
import threading
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from functools import partial
from itertools import count
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path
    from types import FrameType

    from compute_ops.core.state.pin_files import Reader


def _silent() -> None:
    """Say nothing."""


def replaceable() -> bool:
    """Say whether a Ctrl-C now raises KeyboardInterrupt here, by Python's default.

    False outside the main thread, and where the program installed its own
    handler or ignores the signal.
    """
    if threading.current_thread() is not threading.main_thread():
        return False
    return signal.getsignal(signal.SIGINT) is signal.default_int_handler


def _reread(held: HeldInterrupt, reader: Reader, path: Path) -> tuple[str, ...]:
    """Read once, and once more if the held press arrived during a failed read."""
    before = held.pressed
    try:
        return reader(path)
    except OSError, ValueError:
        if before or not held.pressed:
            raise
    return reader(path)


@dataclass(slots=True)
class HeldInterrupt:
    """A SIGINT handler: the first Ctrl-C is noted, the second stops as usual.

    It runs between two bytecodes of the interrupted code, so it only notes the
    press and calls ``say``, whose failure is dropped.
    """

    say: Callable[[], None] = _silent
    pressed: bool = False
    _presses: Iterator[int] = field(default_factory=count)

    def __call__(self, signum: int, frame: FrameType | None) -> None:
        """Hold the first press back; give every later one to Python's handler."""
        if next(self._presses):  # one C call, so that a nested press counts
            signal.signal(signal.SIGINT, signal.default_int_handler)
            signal.default_int_handler(signum, frame)
        self.pressed = True
        with suppress(Exception):  # nothing may be raised into the cleanup
            self.say()

    def survive(self, reader: Reader) -> Reader:
        """Read again where the held press arrived during a read.

        The terminal sends Ctrl-C to child processes too, so the press can kill
        the one which was reading. Reading changes nothing.
        """
        return partial(_reread, self, reader)


@contextmanager
def first_held(held: HeldInterrupt) -> Iterator[None]:
    """Handle SIGINT with ``held`` for this block; call only where replaceable."""
    try:
        signal.signal(signal.SIGINT, held)
        yield
    finally:
        signal.signal(signal.SIGINT, signal.default_int_handler)
