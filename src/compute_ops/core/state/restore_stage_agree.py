#!/usr/bin/env python3
# Fingerprint private pin copies outside any guard, then carry them into a stage.
"""The manifest is unauthenticated: the copied bytes must agree with the database."""

from typing import TYPE_CHECKING

from compute_ops.core.state.backup_pins_readings import read_file
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.restore_stage_copy import copy_pins, staged_pins
from compute_ops.core.state.restore_stage_private import (
    copy_private,
    private_path,
    require_private,
)

if TYPE_CHECKING:
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_stage import Stage
    from compute_ops.core.state.restore_stage_pins import Selection
    from compute_ops.core.state.restore_verify import OpenBackup
    from compute_ops.core.state.restore_verify_workspace import Workspace


def agree_pins(opened: OpenBackup, chosen: Selection, reader: Reader) -> None:
    """Refuse the restore if any private pin copy contradicts the database.

    Runs under no installation guard and no SQLite scope, before any stage
    exists. The local ``reader`` sees only digest-checked private copies in the
    verification workspace. Each must yield one fingerprint equal to the
    recorded host key's; a contradiction or an unreadable file means the
    backup's evidence is inconsistent. The copies must be exactly the verified
    bytes both before and after the reader runs.
    """
    copy_private(opened.source, opened.space, chosen.preserved)
    for slot, recorded in chosen.keys.items():
        found = read_file(private_path(opened.space, slot), reader).fingerprint
        if found != recorded:
            message = "Private known-hosts key contradicts the recorded host key"
            raise SnapshotMismatchError(message)
    require_private(opened.space, chosen.preserved)


def carry_pins(
    job: Publication, stage: Stage, space: Workspace, chosen: Selection
) -> None:
    """Stage the same verified bytes and require exactly the intended pin set."""
    copy_pins(job, stage, space, chosen.preserved)
    if staged_pins(job, stage) != chosen.inventory:
        message = "Staged known-hosts differ from the preserved pin set"
        raise SnapshotMismatchError(message)
