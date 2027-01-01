#!/usr/bin/env python3
# Imported wherever a line on standard error must never fail the work around it.
"""Write one line to standard error, or drop it; only the standard library."""

import sys
from contextlib import suppress
from io import BufferedWriter
from typing import TextIO


def _write_all(binary: BufferedWriter, data: bytes) -> None:
    """Write through the raw stream, past short writes, until it takes nothing."""
    rest = memoryview(data)
    while rest and (taken := binary.raw.write(rest)):
        rest = rest[taken:]


def warn_on_stderr(text: str, stream: TextIO | None = None) -> None:
    """Show a warning on standard error, whether or not progress is wanted.

    ``stream`` replaces standard error for a caller which was given one. A
    closed or unwritable stream is ignored: a lost warning must not fail a
    rental. The line bypasses the stream's buffer, because bytes left there by a
    failed write would make the interpreter exit with its own error status. A
    short write is continued until the line is written or a write takes nothing.
    """
    stream = sys.stderr if stream is None else stream
    if stream is None:
        return
    line = f"{text}\n"
    with suppress(Exception):  # a stream may fail in any way; the work goes on
        stream.flush()
        binary = getattr(stream, "buffer", None)
        if isinstance(binary, BufferedWriter):
            _write_all(binary, line.encode())
        else:
            stream.write(line)
            stream.flush()
