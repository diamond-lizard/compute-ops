#!/usr/bin/env python3
# Check a warning on standard error is written whole even when a write is short.
"""A raw write may take fewer bytes than given; the rest is written, not dropped."""

from io import BufferedWriter, RawIOBase
from typing import TYPE_CHECKING

from compute_ops.core.stderr_line import warn_on_stderr

if TYPE_CHECKING:
    from collections.abc import Buffer


class ShortRaw(RawIOBase):
    """A raw stream which takes at most three bytes per write and keeps them."""

    def __init__(self) -> None:
        """Start with nothing written."""
        self.kept = b""

    def writable(self) -> bool:
        """Accept writes."""
        return True

    def write(self, data: Buffer, /) -> int:
        """Keep at most three bytes and say how many were kept."""
        taken = bytes(memoryview(data)[:3])
        self.kept += taken
        return len(taken)


class Stream:
    """The part of a text stream a warning uses, over a binary buffer."""

    def __init__(self, raw: ShortRaw) -> None:
        """Wrap the short raw stream in a buffered writer."""
        self.buffer = BufferedWriter(raw)

    def flush(self) -> None:
        """Flush nothing: the warning bypasses the buffer."""


def test_a_short_write_is_continued_until_the_whole_line_is_written() -> None:
    raw = ShortRaw()
    warn_on_stderr("a long reply " * 5, Stream(raw))  # type: ignore[arg-type]
    assert raw.kept == ("a long reply " * 5 + "\n").encode()
