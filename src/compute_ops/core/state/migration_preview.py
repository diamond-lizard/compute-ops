#!/usr/bin/env python3
# Inspect migration candidates without creating a root, lock, backup or database.
"""Separate genuine absence from a refused or damaged installation."""

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.backup_snapshot_evidence import capture
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.layout import Status, inspect_layout
from compute_ops.core.state.layout_entries import GUARD, WRITER, entries
from compute_ops.core.state.locks import writer
from compute_ops.core.state.managed_paths import pin_directory
from compute_ops.core.state.migration_source_scope import migration_snapshot
from compute_ops.core.state.older_schema import OLDER_SCHEMA_ADVICE
from compute_ops.core.state.schema import APPLICATION_ID, SCHEMA_VERSION, StateError
from compute_ops.core.state.state_root import existing_root

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.backup_snapshot_evidence import SnapshotEvidence
    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.migration_atomic import MigrationStep


@dataclass(frozen=True, slots=True)
class MigrationPreview:
    """Operator-facing facts without account evidence."""

    database: Path
    source_version: int
    target_version: int
    changes: str
    backup: Path


def _names(root: Path) -> frozenset[str]:
    with ExitStack() as stack:
        directory = pin_directory(stack, root)
        found = entries(directory)
        found.require_coordination(directory)
        return found.names


@contextmanager
def migration_writer(root: Path) -> Iterator[WriterLock | None]:
    """Borrow the existing writer, or report a genuinely absent installation."""
    found = existing_root(root)
    if found is None or WRITER not in _names(found):
        yield None
        return
    with writer(root) as owner:
        directory = owner.require_root(owner.root)
        found_entries = entries(directory)
        found_entries.require_coordination(directory)
        yield owner if GUARD in found_entries.names else None


def read_candidate(
    db: sqlite3.Connection, step: MigrationStep | None
) -> SnapshotEvidence:
    """Admit the current schema or the exact registered source."""
    application = db.execute("PRAGMA application_id").fetchone()[0]
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if application != APPLICATION_ID:
        message = "Unrecognized state database; refusing schema migration"
        raise StateError(message)
    if step is not None and version == step.source_version:
        evidence = step.read_source(db)
        if (evidence.application_id, evidence.schema_version) != (application, version):
            message = "Migration source evidence disagrees with the database header"
            raise StateError(message)
        return evidence
    if version == SCHEMA_VERSION:
        return capture(db)
    older = f"this release cannot upgrade it. {OLDER_SCHEMA_ADVICE}"
    advice = older if version < SCHEMA_VERSION else "use compatible software"
    message = f"No supported migration from state schema {version}; {advice}"
    raise StateError(message)


def inspect_candidate(
    owner: WriterLock, step: MigrationStep | None
) -> tuple[Path, SnapshotEvidence] | None:
    """Inspect the guarded active database or report no installation."""
    with installation_guard(owner.root) as guard:
        if inspect_layout(guard).status is Status.ABSENT:
            return None
        with (
            guarded_installation(guard, owner) as tree,
            migration_snapshot(tree, lambda db: read_candidate(db, step)) as view,
        ):
            return tree.path, view.evidence
