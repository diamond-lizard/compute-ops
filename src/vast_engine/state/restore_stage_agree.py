#!/usr/bin/env python3
# Copy the selected pins, then require each staged copy to match its recorded key.
"""The manifest is unauthenticated: the staged bytes must agree with the database."""

from typing import TYPE_CHECKING

from vast_engine.state.backup_pins_copy import DIRECTORY
from vast_engine.state.backup_pins_readings import read_file
from vast_engine.state.backup_snapshot_evidence import SnapshotMismatchError
from vast_engine.state.restore_stage_copy import copy_pins, staged_pins

if TYPE_CHECKING:
    from vast_engine.state.pin_files import Reader
    from vast_engine.state.publication_io import Publication
    from vast_engine.state.publication_stage import Stage
    from vast_engine.state.restore_source import Source
    from vast_engine.state.restore_stage_pins import Selection


def _require_set(job: Publication, stage: Stage, chosen: Selection) -> None:
    if staged_pins(job, stage) != chosen.inventory:
        message = "Staged known-hosts differ from the preserved pin set"
        raise SnapshotMismatchError(message)


def carry_pins(
    job: Publication, stage: Stage, source: Source, chosen: Selection, reader: Reader
) -> None:
    """Copy the chosen pins and refuse the stage if any copy contradicts the database.

    The local ``reader`` runs on the exact staged copies, outside every
    installation scope. Each must yield one fingerprint equal to the recorded
    host key's; a contradiction or an unreadable file means the backup's
    evidence is inconsistent, so the stage is refused rather than given a pin
    it does not prove. The staged inventory must equal the intended set both
    before and after the reader runs.
    """
    copy_pins(job, stage, source, chosen.preserved)
    _require_set(job, stage, chosen)
    base = job.guard.root / stage.name / DIRECTORY
    for slot, recorded in chosen.keys.items():
        if read_file(base / slot, reader).fingerprint != recorded:
            message = "Staged known-hosts key contradicts the recorded host key"
            raise SnapshotMismatchError(message)
    _require_set(job, stage, chosen)
