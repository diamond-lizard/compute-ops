#!/usr/bin/env python3
# Imported by the progress bars: a stream on which a failed write is dropped.
"""A bar must never end the work it shows, so its stream takes every write."""

from contextlib import suppress
from typing import TextIO


class QuietStream:
    """Pass writes to ``stream``, dropping any it cannot take.

    It answers the other attributes of ``stream``, so that a bar can measure the
    terminal behind it. It does not compare equal to it: a bar would then flush
    the process streams itself, past this wrapper.
    """

    def __init__(self, stream: TextIO) -> None:
        """Borrow the stream; it is never closed here."""
        self._stream = stream

    def write(self, text: str) -> None:
        """Write, or drop the text of a closed or broken stream."""
        with suppress(OSError, ValueError):
            self._stream.write(text)

    def flush(self) -> None:
        """Flush, ignoring a closed or broken stream."""
        with suppress(OSError, ValueError):
            self._stream.flush()

    def __getattr__(self, name: str) -> object:
        """Answer everything else, such as the encoding, from the stream."""
        return getattr(self._stream, name)
