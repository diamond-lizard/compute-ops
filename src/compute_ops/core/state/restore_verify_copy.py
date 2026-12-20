#!/usr/bin/env python3
# Copy the backup database into the private workspace and prove its bytes.
"""Digest what was streamed, then reread the copy; both must equal the manifest."""

import hashlib
import os
from contextlib import ExitStack
from typing import TYPE_CHECKING, BinaryIO, Final

from compute_ops.core.state.backup_pins_source import read_digest
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.managed_paths import open_existing, verify_file
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest import BackupManifest
    from compute_ops.core.state.restore_source import Source
    from compute_ops.core.state.restore_verify_workspace import Workspace

_CREATE: Final = os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
_CHUNK: Final = 1 << 20
HEADER_BYTES: Final = 100


def _stream(source: int, target: BinaryIO, limit: int) -> tuple[int, str]:
    """Write each chunk, hash that same chunk, and refuse bytes beyond ``limit``."""
    hasher = hashlib.sha256()
    size = 0
    while chunk := os.read(source, _CHUNK):
        size += len(chunk)
        if size > limit:
            message = "Backup database is larger than its manifest declares"
            raise SnapshotMismatchError(message)
        target.write(chunk)
        hasher.update(chunk)
    target.flush()
    return size, hasher.hexdigest()


def copy_database(source: Source, space: Workspace, manifest: BackupManifest) -> bytes:
    """Copy snapshot.sqlite3 into a new 0600 file and return its first 100 bytes.

    The source is only read. SQLite is not involved. The streamed digest and a
    fresh read of the copy must both equal the manifest's size and digest.
    """
    want = (manifest.database_size, manifest.database_digest)
    with ExitStack() as stack:
        origin = open_existing(stack, source.fd, NAME)
        copy = stack.enter_context(descriptor(NAME, _CREATE, directory=space.fd))
        os.fchmod(copy, 0o600)
        with os.fdopen(copy, "wb", closefd=False) as target:
            streamed = _stream(origin, target, manifest.database_size)
        verify_file(source.fd, NAME, origin)
        if streamed != want:
            message = "Backup database bytes differ from the manifest"
            raise SnapshotMismatchError(message)
        os.lseek(copy, 0, os.SEEK_SET)
        if read_digest(copy) != want:
            message = "Private database copy differs from the verified bytes"
            raise StateError(message)
        return os.pread(copy, HEADER_BYTES, 0)
