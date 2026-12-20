#!/usr/bin/env python3
# Verify a backup directory without altering it; imported, never run.
"""Check bytes and evidence only. The manifest is not authenticated by this."""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.restore_source import pinned_source
from compute_ops.core.state.restore_source_manifest import manifest_bytes
from compute_ops.core.state.restore_source_pins import verify_pins
from compute_ops.core.state.restore_verify_copy import copy_database
from compute_ops.core.state.restore_verify_database import verify_database
from compute_ops.core.state.restore_verify_scratch import pinned_scratch
from compute_ops.core.state.restore_verify_versions import (
    read_manifest,
    require_database_header,
)
from compute_ops.core.state.restore_verify_workspace import workspace
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.backup_manifest import BackupManifest
    from compute_ops.core.state.backup_manifest_records import Discrepancy, PinRecord
    from compute_ops.core.state.restore_source import Source
    from compute_ops.core.state.restore_verify_workspace import Workspace


@dataclass(frozen=True, slots=True)
class VerifiedBackup:
    """What was checked: the manifest, its pins, and capture-time pin gaps.

    ``gaps`` are manifest discrepancies naming a slot with no captured file.
    They are reported evidence, never trust; discrepancies for slots that do
    have a file stay in ``manifest.discrepancies``.
    """

    manifest: BackupManifest
    pins: tuple[PinRecord, ...]
    gaps: tuple[Discrepancy, ...]


@dataclass(frozen=True, slots=True)
class OpenBackup:
    """A verified backup still held open, with its verified private database copy."""

    source: Source
    manifest: BackupManifest
    pins: tuple[PinRecord, ...]
    space: Workspace


def _manifest(root: int) -> BackupManifest:
    """Read and judge manifest.json before the backup layout is enforced."""
    return read_manifest(manifest_bytes(root))


@contextmanager
def opened_backup(backup: Path, scratch: Path) -> Iterator[OpenBackup]:
    """Verify ``backup`` and keep it pinned, with a private copy under ``scratch``.

    ``scratch`` must be a trusted, owner-only directory that is neither the
    backup nor inside it. The backup is opened read-only by descriptor; SQLite
    sees only the verified private copy. The workspace is removed and the
    inventory rechecked on exit. ``OSError`` is not converted; callers do that.
    """
    with ExitStack() as stack:
        pinned = pinned_source(backup.absolute(), _manifest)
        source, manifest = stack.enter_context(pinned)
        pins = verify_pins(source, manifest)
        parent = pinned_scratch(scratch.absolute(), source.identities)
        space = stack.enter_context(workspace(stack.enter_context(parent)))
        require_database_header(copy_database(source, space, manifest))
        verify_database(space, manifest)
        yield OpenBackup(source, manifest, pins, space)


def verify_backup(backup: Path, scratch: Path) -> VerifiedBackup:
    """Verify ``backup`` using a private copy made under ``scratch``.

    ``scratch`` must be a trusted, owner-only directory that is neither the
    backup nor inside it. The backup is opened read-only by descriptor; SQLite
    sees only a verified private copy, removed before returning. Raises
    ``IncompatibleBackupError`` for an unsupported format or schema,
    ``SnapshotMismatchError`` for bytes or evidence that disagree with the
    manifest, and ``StateError`` for unsafe or unreadable input.
    """
    try:
        with opened_backup(backup, scratch) as opened:
            manifest, pins = opened.manifest, opened.pins
    except OSError as error:
        message = "Cannot read or copy the backup safely; check access and space"
        raise StateError(message) from error
    present = {pin.slot for pin in pins}
    gaps = tuple(d for d in manifest.discrepancies if d.slot not in present)
    return VerifiedBackup(manifest, pins, gaps)
