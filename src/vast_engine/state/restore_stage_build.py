#!/usr/bin/env python3
# Build the stage inside the exclusive section from revalidated private evidence.
"""Nothing is reserved until the recorded evidence and private bytes still agree."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.state.backup_pins_provenance import capture_provenance
from vast_engine.state.backup_snapshot_evidence import SnapshotMismatchError
from vast_engine.state.publication_copy import CopyInput, prepare_copy
from vast_engine.state.restore_stage_agree import carry_pins
from vast_engine.state.restore_stage_check import require_fresh, verify_staged
from vast_engine.state.restore_stage_pins import select_pins
from vast_engine.state.restore_stage_private import require_private
from vast_engine.state.restore_stage_residue import reserve_tracked
from vast_engine.state.restore_stage_source import source_snapshot
from vast_engine.state.restore_stage_types import StagedRestore
from vast_engine.state.transactions import Stamp

if TYPE_CHECKING:
    from contextlib import ExitStack

    from vast_engine.state.publication_io import Publication
    from vast_engine.state.restore_stage_pins import Selection
    from vast_engine.state.restore_stage_residue import Reserved
    from vast_engine.state.restore_stage_types import RestoreRequest
    from vast_engine.state.restore_verify import OpenBackup


@dataclass(frozen=True, slots=True)
class Prepared:
    """The pinned backup still held open, the chosen pins and the stack closing it."""

    opened: OpenBackup
    chosen: Selection
    backup: ExitStack


def selected(opened: OpenBackup) -> Selection:
    """Choose the pins from the verified private database copy, then close it."""
    with source_snapshot(opened) as db:
        return select_pins(opened.manifest, opened.pins, capture_provenance(db))


def build(
    job: Publication,
    opened: OpenBackup,
    chosen: Selection,
    request: RestoreRequest,
    held: Reserved,
) -> StagedRestore:
    """Revalidate the selection and bytes, then reserve and verify the stage."""
    manifest = opened.manifest
    expected = Stamp(manifest.installation_id, manifest.revision)
    with source_snapshot(opened) as db:
        if select_pins(manifest, opened.pins, capture_provenance(db)) != chosen:
            message = "Backup pin evidence changed while the restore was staged"
            raise SnapshotMismatchError(message)
        require_private(opened.space, chosen.preserved)
        stage = reserve_tracked(job, request.destination, held)
        incoming = CopyInput(
            db, expected, request.proof, request.receipt, chosen.inventory
        )
        evidence = prepare_copy(job, stage, incoming)
    carry_pins(job, stage, opened.space, chosen)
    require_fresh(request.destination, evidence)
    recovery = verify_staged(job, stage, evidence)
    request.destination.verify(job, stage.token)
    return StagedRestore(
        stage, evidence, recovery, chosen.excluded, tuple(manifest.discrepancies)
    )
