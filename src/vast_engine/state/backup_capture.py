#!/usr/bin/env python3
# Open the destination and stage, then copy the snapshot and pins into the stage.
"""Run under the writer lock; the caller's stack owns the destination and stage."""

from typing import TYPE_CHECKING

from vast_engine.state.backup_destination import backup_destination
from vast_engine.state.backup_directory import staged_directory
from vast_engine.state.backup_pins import copy_pins
from vast_engine.state.backup_snapshot import copy_snapshot
from vast_engine.state.backup_snapshot_files import NAME
from vast_engine.state.backup_space import require_space
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from vast_engine.state.backup_media import BackupMedia
    from vast_engine.state.backup_pins import CopiedPins
    from vast_engine.state.backup_snapshot import BackupSnapshot
    from vast_engine.state.backup_stage import StagedDirectory
    from vast_engine.state.locks import WriterLock


def capture(
    stack: ExitStack,
    owner: WriterLock,
    media: BackupMedia,
    to: Path | None,
    stages: list[Path],
) -> tuple[StagedDirectory, BackupSnapshot, CopiedPins]:
    """Copy one snapshot and the pins; record the stage path as soon as it exists."""
    with installation(owner.root, owner) as tree, snapshot(tree) as db:
        target = stack.enter_context(
            backup_destination(owner, tree, media.filesystem, to)
        )
        require_space(db, tree, target.parent.fd, media.available)
        stage = stack.enter_context(
            staged_directory(target.parent, target.final, media.filesystem)
        )
        stages.append(stage.path)
        database = copy_snapshot(db, owner, stage.path / NAME)
        pins = copy_pins(tree, db, stage)
    return stage, database, pins
