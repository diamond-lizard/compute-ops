#!/usr/bin/env python3
# Read the backup manifest bytes through the pinned directory; imported, never run.
"""Stop just past the size cap; decoding and version checks happen elsewhere."""

import os
from contextlib import ExitStack
from typing import Final

from compute_ops.core.state.backup_artifact import MANIFEST_NAME
from compute_ops.core.state.backup_manifest_codec import MAX_BYTES
from compute_ops.core.state.managed_paths import open_existing, verify_file

_CHUNK: Final = 1 << 20


def manifest_bytes(root: int) -> bytes:
    """Read manifest.json below the pinned directory, requiring the same safe file."""
    chunks: list[bytes] = []
    total = 0
    with ExitStack() as stack:
        fd = open_existing(stack, root, MANIFEST_NAME)
        while total <= MAX_BYTES and (chunk := os.read(fd, _CHUNK)):
            chunks.append(chunk)
            total += len(chunk)
        verify_file(root, MANIFEST_NAME, fd)
    return b"".join(chunks)
