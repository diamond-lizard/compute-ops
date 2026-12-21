#!/usr/bin/env python3
# Stage a verified backup as a private recovery installation; never switch it in.
"""Build, verify and hand back a stage; the active installation is untouched."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.restore_snapshot_identity import require_admitted
from compute_ops.core.state.restore_stage_agree import agree_pins
from compute_ops.core.state.restore_stage_build import Prepared, build, selected
from compute_ops.core.state.restore_stage_failure import cleaning, converted
from compute_ops.core.state.restore_stage_types import RestoreRequest, StagedRestore
from compute_ops.core.state.restore_verify import opened_backup

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.publication_context import Storage

__all__ = ["RestoreRequest", "StagedRestore", "stage_restore"]


def _staged(
    owner: WriterLock, storage: Storage, ready: Prepared, request: RestoreRequest
) -> StagedRestore:
    """Hold the exclusive guard only for the namespace work; clean up inside it.

    The backup is closed after a successful build but before the guard and the
    cleanup scope end, so a refusal at that exit still removes the stage.
    """
    with installation_guard(owner.root, exclusive=owner, prepare=True) as guard:
        job = storage.checked(guard)
        with cleaning(job) as held:
            staged = build(job, ready, request, held)
            ready.backup.close()
            return staged


def _prepared(
    owner: WriterLock,
    storage: Storage,
    backup: Path,
    scratch: Path,
    request: RestoreRequest,
) -> StagedRestore:
    with ExitStack() as stack:
        opened = stack.enter_context(opened_backup(backup, scratch))
        admission = request.admission
        identity: str | None = None
        if admission is not None:
            identity = require_admitted(
                admission, opened.manifest, request.receipt.snapshot_id
            )
        chosen = selected(opened)
        agree_pins(opened, chosen, request.reader)
        ready = Prepared(opened, chosen, stack, identity)
        return _staged(owner, storage, ready, request)


def stage_restore(
    owner: WriterLock,
    storage: Storage,
    backup: Path,
    scratch: Path,
    request: RestoreRequest,
) -> StagedRestore:
    """Verify ``backup``, then build and verify a private recovery stage from it.

    The caller holds the writer for the whole call and no installation guard.
    An admitted snapshot is compared with the verified manifest and the
    receipt before the reader runs or anything is reserved.
    The database bytes and every pin file are checked against the manifest and
    copied privately first. The request's local reader then runs on those
    private copies with no guard and no SQLite scope, and must return exactly
    the recorded host key for each, else the restore is refused before
    anything is reserved. Only then is the exclusive guard taken, no longer
    than the namespace work needs and never while the reader or a child runs:
    the copies and recorded evidence are revalidated, the stage is built from
    those same bytes and its inventory must equal exactly the intended set.
    The pinned backup is closed under the guard too, so a refusal there still
    removes the stage. The stage holds a fresh installation identity, retired
    restored authority and a persisted recovery gate; other pins are reported
    and get no file. Nothing is published, no provider is contacted and the
    active installation and receipt are left as they were. On failure a
    provably owned stage is removed under the guard; any other stage left is
    kept and named in a note. Raises ``IncompatibleBackupError`` or
    ``SnapshotMismatchError`` for a bad backup or stage and ``StateError`` for
    everything else.
    """
    try:
        return _prepared(owner, storage, backup, scratch, request)
    except BaseException as error:
        failure = converted(error)
        if failure is error:
            raise
        raise failure from error
