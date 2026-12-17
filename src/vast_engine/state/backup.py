#!/usr/bin/env python3
# Capture one verified local state backup under the state writer lock.
"""Publish only after independent SQLite, pin and manifest verification."""

import sqlite3
from contextlib import ExitStack
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from vast_engine.state.backup_artifact import seal_artifact
from vast_engine.state.backup_destination import backup_destination
from vast_engine.state.backup_directory import staged_directory
from vast_engine.state.backup_manifest_records import Discrepancy
from vast_engine.state.backup_pins import assess_pins, copy_pins
from vast_engine.state.backup_snapshot import copy_snapshot
from vast_engine.state.backup_snapshot_files import NAME
from vast_engine.state.backup_space import free_bytes, require_space
from vast_engine.state.database import snapshot
from vast_engine.state.filesystem import native_filesystem
from vast_engine.state.installation import installation
from vast_engine.state.locks import writer
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from vast_engine.state.backup_manifest import BackupManifest
    from vast_engine.state.backup_pins import CopiedPins
    from vast_engine.state.backup_snapshot import BackupSnapshot
    from vast_engine.state.backup_stage import StagedDirectory
    from vast_engine.state.filesystem import Filesystem
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.pin_files import Reader


@dataclass(frozen=True, slots=True)
class BackupMedia:
    """Local filesystem effects used by capture, including the capacity check."""

    filesystem: Filesystem = field(default_factory=native_filesystem)
    available: Callable[[int], int] = free_bytes


@dataclass(frozen=True, slots=True)
class BackupResult:
    """The durable published location and its strictly verified manifest."""

    path: Path
    manifest: BackupManifest


def _capture(
    stack: ExitStack, owner: WriterLock, media: BackupMedia, to: Path | None
) -> tuple[StagedDirectory, BackupSnapshot, CopiedPins]:
    with installation(owner.root, owner) as tree, snapshot(tree) as db:
        target = stack.enter_context(
            backup_destination(owner, tree, media.filesystem, to)
        )
        require_space(db, tree, target.parent.fd, media.available)
        stage = stack.enter_context(
            staged_directory(target.parent, target.final, media.filesystem)
        )
        database = copy_snapshot(db, owner, stage.path / NAME)
        pins = copy_pins(tree, db, stage)
    return stage, database, pins


def backup_locked(
    owner: WriterLock, reader: Reader, media: BackupMedia, to: Path | None = None
) -> BackupResult:
    """Borrow an idle writer; fingerprint copies outside the live SQL and guard."""
    owner.activity.require_idle()
    owner.write_slot.require_idle()
    try:
        with ExitStack() as stack:
            stage, database, pins = _capture(stack, owner, media, to)
            findings = assess_pins(stage, pins, reader)
            discrepancies = tuple(Discrepancy(slot=s, kind=k) for s, k in findings)
            manifest = seal_artifact(stage, database, pins.records, discrepancies)
            owner.require_root(owner.root)
            return BackupResult(stage.publish(), manifest)
    except (OSError, sqlite3.Error) as error:
        message = "Cannot capture a verified state backup; inspect local storage"
        raise StateError(message) from error


def backup_state(
    root: Path,
    reader: Reader,
    to: Path | None = None,
    *,
    media: BackupMedia | None = None,
) -> BackupResult:
    """Capture an existing installation without initialization or provider access."""
    with writer(root) as owner:
        return backup_locked(owner, reader, media or BackupMedia(), to)
