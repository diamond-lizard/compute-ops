#!/usr/bin/env python3
# Admit the named backup before any prompt, without touching the destination.
"""Pin and verify once; identity and incoming evidence come from the same pin."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_stop import refusing
from compute_ops.core.recovery.preflight_evidence import capture_incoming
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.restore_anchor import require_anchored
from compute_ops.core.state.restore_separation import require_separate_inputs
from compute_ops.core.state.restore_snapshot_identity import (
    Admission,
    snapshot_identity,
)
from compute_ops.core.state.restore_stage_source import source_snapshot
from compute_ops.core.state.restore_verify import opened_backup
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.recovery.install_ports import RestoreInput
    from compute_ops.core.recovery.preflight_types import Exposure
    from compute_ops.core.state.publication_context import Storage
    from compute_ops.core.state.restore_verify import OpenBackup


@dataclass(frozen=True, slots=True, kw_only=True)
class Admitted:
    """The verified identity, the readable incoming evidence and the real path."""

    admission: Admission
    incoming: Exposure
    resolved: Path
    identity: tuple[int, int]
    ended: frozenset[str] = frozenset()


def _named(source: Path) -> tuple[Path, tuple[int, int]]:
    path = source.resolve(strict=True)
    info = path.stat()
    return path, (info.st_dev, info.st_ino)


def same_source(source: Path, admitted: Admitted) -> bool:
    """Tell whether the named backup still resolves to the verified directory."""
    try:
        return _named(source) == (admitted.resolved, admitted.identity)
    except OSError:
        return False


def _resolved(source: Path, opened: OpenBackup) -> tuple[Path, tuple[int, int]]:
    """Show the resolved path, which must be exactly the pinned directory."""
    path, identity = _named(source)
    if identity != directory_identity(opened.source.fd):
        message = f"Backup path {source} no longer names the verified directory"
        raise StateError(message)
    return path, identity


def _admitted(opened: OpenBackup, source: Path) -> Admitted:
    resolved, identity = _resolved(source, opened)
    admission = Admission(snapshot_identity(opened.manifest))
    with source_snapshot(opened) as db:
        incoming = capture_incoming(db, resolved)
    return Admitted(
        admission=admission, incoming=incoming, resolved=resolved, identity=identity
    )


def admit(request: RestoreInput, storage: Storage) -> Admitted:
    """Refuse unsafe input, protected overlap and incompatible backups early."""
    with refusing(RefusalKind.UNSAFE_ROOT, request.root):
        require_anchored(request.root, storage)
    with refusing(RefusalKind.UNSAFE_INPUT, request.source):
        require_separate_inputs(request.root, storage)
        with opened_backup(request.source, request.scratch) as opened:
            return _admitted(opened, request.source)
