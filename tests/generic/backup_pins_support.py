#!/usr/bin/env python3
# Build disposable installations, stages and guarded snapshots for pin backup tests.
"""Real writer, installation and stage; explicit filesystem faults, no patches."""

import os
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from installation_support import install
from observation_support import advance

from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.backup_parent import Parent
from compute_ops.core.state.backup_pins import CopiedPins, assess_pins, copy_pins
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.backup_pins_compare import Finding
    from compute_ops.core.state.filesystem import Filesystem
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.pin_files import Reader


@dataclass(frozen=True, slots=True)
class Taken:
    """A kept stage path with what the copy and the assessment returned."""

    path: Path
    copied: CopiedPins
    found: tuple[Finding, ...]


def hosts(root: Path) -> Path:
    """Spell the live known-hosts directory independently of the library."""
    return root / "active" / "known-hosts"


def put(root: Path, name: str, data: bytes = b"", mode: int = 0o600) -> Path:
    """Write one live known-hosts entry with an exact mode."""
    path = hosts(root) / name
    path.write_bytes(data)
    path.chmod(mode)
    return path


def settled(root: Path, stop: str = "mount") -> None:
    """Install a bound rental whose slot-1 file is absent; stop at ``stop``."""
    install(root)
    (hosts(root) / "0000000000000001").unlink()
    with writer(root) as owner:
        advance(owner, stop)


@contextmanager
def parent_of(tmp_path: Path) -> Iterator[Parent]:
    """Pin a fresh destination directory."""
    base = tmp_path / "out"
    base.mkdir()
    fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield Parent(base, fd)
    finally:
        os.close(fd)


@contextmanager
def guarded(root: Path) -> Iterator[tuple[Installation, sqlite3.Connection]]:
    """Hold the writer, its grant and an open snapshot, as a backup would."""
    with writer(root) as owner, installation(root, owner) as tree, snapshot(tree) as db:
        yield tree, db


def take(
    root: Path, base: Parent, reader: Reader, fs: Filesystem | None = None
) -> Taken:
    """Copy under the guard, then assess outside it with the stage still open."""
    with staged_directory(base, "backup", fs or native_filesystem()) as stage:
        with guarded(root) as (tree, db):
            copied = copy_pins(tree, db, stage)
        return Taken(stage.path, copied, assess_pins(stage, copied, reader))
