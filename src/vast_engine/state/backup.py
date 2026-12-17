#!/usr/bin/env python3
# Capture one verified local state backup under the state writer lock.
"""Publish only after independent SQLite, pin and manifest verification."""

import sqlite3
from contextlib import ExitStack
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.state.backup_artifact import seal_artifact
from vast_engine.state.backup_capture import capture
from vast_engine.state.backup_diagnostics import capture_failure
from vast_engine.state.backup_manifest_records import Discrepancy
from vast_engine.state.backup_media import BackupMedia
from vast_engine.state.backup_pins import assess_pins
from vast_engine.state.locks import writer
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.backup_manifest import BackupManifest
    from vast_engine.state.locks import WriterLock
    from vast_engine.state.migration_source_types import MigrationRequest
    from vast_engine.state.pin_files import Reader


@dataclass(frozen=True, slots=True)
class BackupResult:
    """The durable published location and its strictly verified manifest."""

    path: Path
    manifest: BackupManifest


def backup_locked(
    owner: WriterLock,
    reader: Reader,
    media: BackupMedia,
    to: Path | MigrationRequest | None = None,
) -> BackupResult:
    """Borrow an idle writer; fingerprint copies outside the live SQL and guard.

    A ``MigrationRequest`` instead of ``to`` backs up an admitted older schema.
    """
    owner.activity.require_idle()
    owner.write_slot.require_idle()
    stages: list[Path] = []
    try:
        with ExitStack() as stack:
            stage, database, pins = capture(stack, owner, media, to, stages)
            findings = assess_pins(stage, pins, reader)
            discrepancies = tuple(Discrepancy(slot=s, kind=k) for s, k in findings)
            manifest = seal_artifact(stage, database, pins.records, discrepancies)
            owner.require_root(owner.root)
            return BackupResult(stage.publish(), manifest)
    except (OSError, sqlite3.Error) as error:
        raise StateError(capture_failure(stages)) from error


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
