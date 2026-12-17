#!/usr/bin/env python3
# Stage a verified backup as a private recovery installation; never switch it in.
"""Build, verify and hand back a stage; the active installation is untouched."""

import sqlite3
from typing import TYPE_CHECKING

from vast_engine.state.publication_copy import CopyInput, prepare_copy
from vast_engine.state.restore_stage_check import require_fresh, verify_staged
from vast_engine.state.restore_stage_pins import classify_pins
from vast_engine.state.restore_stage_residue import (
    Reserved,
    release,
    reserve_tracked,
)
from vast_engine.state.restore_stage_source import source_snapshot
from vast_engine.state.restore_stage_types import RestoreRequest, StagedRestore
from vast_engine.state.restore_verify import opened_backup
from vast_engine.state.schema import StateError
from vast_engine.state.transactions import Stamp

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.publication_io import Publication
    from vast_engine.state.restore_verify import OpenBackup

__all__ = ["RestoreRequest", "StagedRestore", "stage_restore"]

_FAILED = "Cannot stage the restore safely; check access and space"


def _build(
    job: Publication, opened: OpenBackup, request: RestoreRequest, held: Reserved
) -> StagedRestore:
    manifest = opened.manifest
    expected = Stamp(manifest.installation_id, manifest.revision)
    with source_snapshot(opened) as db:
        stage = reserve_tracked(job, request.destination, held)
        incoming = CopyInput(db, expected, request.proof, request.receipt, ())
        evidence = prepare_copy(job, stage, incoming)
    require_fresh(request.destination, evidence)
    recovery = verify_staged(job, stage, evidence)
    request.destination.verify(job, stage.token)
    pins = classify_pins(manifest, opened.pins)
    return StagedRestore(stage, evidence, recovery, pins, tuple(manifest.discrepancies))


def _converted(error: BaseException) -> BaseException:
    """Report storage and SQLite failures as state errors; keep everything else."""
    if isinstance(error, OSError | sqlite3.Error):
        converted = StateError(_FAILED)
        converted.__cause__ = error
        return converted
    return error


def stage_restore(
    job: Publication, backup: Path, scratch: Path, request: RestoreRequest
) -> StagedRestore:
    """Verify ``backup``, then build and verify a private recovery stage from it.

    Runs under the caller's exclusive guard. The database bytes and every pin
    file are checked against the manifest first. The stage holds a fresh
    installation identity, retired restored authority and a persisted
    recovery gate, and no pin file: no trusted endpoint proof exists, so each
    backed-up pin is reported as discrepant or unproven instead. Nothing is
    published, nothing contacts a provider and the active installation and
    receipt are left as they were, and rechecked. On any failure the stage is
    removed when this writer provably owns it; otherwise it, or any stage
    directory a failed reservation left, is kept and named in a note on the
    raised error. Raises ``IncompatibleBackupError`` or ``SnapshotMismatchError``
    for a bad backup and ``StateError`` for everything else, including storage
    failures.
    """
    held = Reserved()
    try:
        with opened_backup(backup, scratch) as opened:
            return _build(job, opened, request, held)
    except BaseException as error:
        failure = _converted(error)
        release(job, held, failure)
        if failure is error:
            raise
        raise failure from error
