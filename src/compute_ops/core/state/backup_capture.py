#!/usr/bin/env python3
# Open the destination and stage, then copy the snapshot and pins into the stage.
"""Run under the writer lock; the caller's stack owns the destination and stage."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_destination import backup_destination
from compute_ops.core.state.backup_directory import staged_directory
from compute_ops.core.state.backup_pins import copy_pins
from compute_ops.core.state.backup_snapshot import copy_snapshot
from compute_ops.core.state.backup_snapshot_evidence import Admission, require_same
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.backup_space import require_space
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.migration_source_scope import migration_snapshot
from compute_ops.core.state.migration_source_types import MigrationRequest

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path

    from compute_ops.core.state.backup_media import BackupMedia
    from compute_ops.core.state.backup_pins import CopiedPins
    from compute_ops.core.state.backup_snapshot import BackupSnapshot
    from compute_ops.core.state.backup_stage import StagedDirectory
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.locks import WriterLock


def _source(
    scope: ExitStack, tree: Installation, request: MigrationRequest | None
) -> tuple[sqlite3.Connection, Admission | None]:
    """Open the current-schema snapshot, or the admitted one matching its preview."""
    if request is None:
        return scope.enter_context(snapshot(tree)), None
    view = scope.enter_context(migration_snapshot(tree, request.evidence))
    require_same(request.expected, view.evidence)
    return view.db, Admission(request.evidence, view.evidence)


def capture(
    stack: ExitStack,
    owner: WriterLock,
    media: BackupMedia,
    to: Path | MigrationRequest | None,
    stages: list[Path],
) -> tuple[StagedDirectory, BackupSnapshot, CopiedPins]:
    """Copy one snapshot and the pins; record the stage path as soon as it exists.

    A ``MigrationRequest`` replaces ``to``: its admitted source must equal its
    preview before any directory is created, and it publishes under the default
    backups directory only.
    """
    if isinstance(to, MigrationRequest):
        request, where, name = to, None, to.final
    else:
        request, where, name = None, to, None
    with installation(owner.root, owner) as tree, ExitStack() as scope:
        db, admission = _source(scope, tree, request)
        target = stack.enter_context(
            backup_destination(owner, tree, media.filesystem, where, name=name)
        )
        require_space(db, tree, target.parent.fd, media.available)
        stage = stack.enter_context(
            staged_directory(target.parent, target.final, media.filesystem)
        )
        stages.append(stage.path)
        database = copy_snapshot(db, owner, stage.path / NAME, admission=admission)
        pins = copy_pins(tree, db, stage)
    return stage, database, pins
