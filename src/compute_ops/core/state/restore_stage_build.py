#!/usr/bin/env python3
# Build the stage inside the exclusive section from revalidated private evidence.
"""Nothing is reserved until the recorded evidence and private bytes still agree."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_pins_provenance import capture_provenance
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.publication_copy import CopyInput, prepare_copy
from compute_ops.core.state.restore_stage_agree import carry_pins
from compute_ops.core.state.restore_stage_check import require_fresh, verify_staged
from compute_ops.core.state.restore_stage_pins import select_pins
from compute_ops.core.state.restore_stage_private import require_private
from compute_ops.core.state.restore_stage_residue import reserve_tracked
from compute_ops.core.state.restore_stage_source import source_snapshot
from compute_ops.core.state.restore_stage_types import StagedRestore
from compute_ops.core.state.transactions import Stamp

if TYPE_CHECKING:
    from contextlib import ExitStack

    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.restore_stage_pins import Selection
    from compute_ops.core.state.restore_stage_residue import Reserved
    from compute_ops.core.state.restore_stage_types import RestoreRequest
    from compute_ops.core.state.restore_verify import OpenBackup


@dataclass(frozen=True, slots=True)
class Prepared:
    """The pinned backup still held open, the chosen pins and the stack closing it."""

    opened: OpenBackup
    chosen: Selection
    backup: ExitStack
    identity: str | None = None


def selected(opened: OpenBackup) -> Selection:
    """Choose the pins from the verified private database copy, then close it."""
    with source_snapshot(opened) as db:
        return select_pins(opened.manifest, opened.pins, capture_provenance(db))


def build(
    job: Publication, ready: Prepared, request: RestoreRequest, held: Reserved
) -> StagedRestore:
    """Revalidate the selection and bytes, then reserve and verify the stage."""
    opened, chosen = ready.opened, ready.chosen
    manifest = opened.manifest
    expected = Stamp(manifest.installation_id, manifest.revision)
    with source_snapshot(opened) as db:
        if select_pins(manifest, opened.pins, capture_provenance(db)) != chosen:
            message = "Backup pin evidence changed while the restore was staged"
            raise SnapshotMismatchError(message)
        require_private(opened.space, chosen.preserved)
        stage = reserve_tracked(job, request.destination, held)
        incoming = CopyInput(
            db,
            expected,
            request.proof,
            request.receipt,
            chosen.inventory,
            request.admission,
            ready.identity,
        )
        evidence = prepare_copy(job, stage, incoming)
    carry_pins(job, stage, opened.space, chosen)
    require_fresh(request.destination, evidence)
    recovery = verify_staged(job, stage, evidence)
    request.destination.verify(job, stage.token)
    return StagedRestore(
        stage, evidence, recovery, chosen.excluded, tuple(manifest.discrepancies)
    )
