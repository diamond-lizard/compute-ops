#!/usr/bin/env python3
# Read the backup manifest bytes through the pinned directory; imported, never run.
"""Stop just past the size cap; decoding and version checks happen elsewhere."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING, Final

from vast_engine.state.backup_artifact import MANIFEST_NAME
from vast_engine.state.backup_manifest_codec import MAX_BYTES
from vast_engine.state.managed_paths import open_existing, verify_file

if TYPE_CHECKING:
    from vast_engine.state.restore_source import Source

_CHUNK: Final = 1 << 20


def manifest_bytes(source: Source) -> bytes:
    """Read manifest.json, requiring the same safe file before and after."""
    chunks: list[bytes] = []
    total = 0
    with ExitStack() as stack:
        fd = open_existing(stack, source.fd, MANIFEST_NAME)
        while total <= MAX_BYTES and (chunk := os.read(fd, _CHUNK)):
            chunks.append(chunk)
            total += len(chunk)
        verify_file(source.fd, MANIFEST_NAME, fd)
    return b"".join(chunks)
