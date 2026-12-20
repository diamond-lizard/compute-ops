#!/usr/bin/env python3
# Pin a backup directory and inventory exactly its three entries; imported, never run.
"""Open the source by descriptor only: no link following, no write, no mode change."""

import os
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from itertools import islice
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_artifact import MANIFEST_NAME
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.managed_paths import (
    directory_identity,
    pin_directory,
    private_file,
    verify_directory,
)
from compute_ops.core.state.pin_paths import KNOWN_HOSTS
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from compute_ops.core.state.backup_manifest import BackupManifest

ROOT: Final = frozenset({MANIFEST_NAME, NAME, KNOWN_HOSTS})


@dataclass(frozen=True, slots=True)
class Source:
    """The pinned backup directory and its known-hosts directory, borrowed."""

    path: Path
    fd: int
    hosts: int

    @property
    def identities(self) -> frozenset[tuple[int, int]]:
        """Inodes a scratch directory must never be, or be below."""
        return frozenset(directory_identity(fd) for fd in (self.fd, self.hosts))


def listing(fd: int, limit: int) -> list[str]:
    """Return sorted entry names, refusing more than ``limit`` of them."""
    with os.scandir(fd) as entries:
        names = [entry.name for entry in islice(entries, limit + 1)]
    if len(names) > limit:
        message = "Backup directory holds more entries than it declares"
        raise StateError(message)
    return sorted(names)


def _require_names(fd: int) -> None:
    if set(listing(fd, len(ROOT))) != ROOT:
        message = "Backup directory must hold exactly its three declared entries"
        raise StateError(message)


def _recheck(source: Source) -> None:
    """Prove the same directories are still named and still hold the same names."""
    verify_directory(source.path, source.fd)
    verify_directory(source.path / KNOWN_HOSTS, source.hosts)
    _require_names(source.fd)


@contextmanager
def pinned_source(
    path: Path, accept: Callable[[int], BackupManifest]
) -> Iterator[tuple[Source, BackupManifest]]:
    """Pin the directory, judge its manifest, then require the exact inventory.

    ``accept`` reads and judges manifest.json before any layout rule applies,
    so a format with other entries is reported as incompatible, not malformed.
    A link, wrong type, foreign owner, group or world access, extra hard link,
    mount crossing, extra or missing entry is refused. Nothing is created,
    opened for writing or opened by SQLite. The inventory is rechecked on a
    clean exit.
    """
    with ExitStack() as stack:
        try:
            root = pin_directory(stack, path)
            manifest = accept(root)
        except OSError as error:
            message = "Cannot open the backup directory safely"
            raise StateError(message) from error
        try:
            _require_names(root)
            private_file(root, NAME)
            hosts = pin_directory(stack, path / KNOWN_HOSTS, root)
        except OSError as error:
            message = "Cannot open the backup directory safely"
            raise StateError(message) from error
        source = Source(path, root, hosts)
        yield source, manifest
        _recheck(source)
