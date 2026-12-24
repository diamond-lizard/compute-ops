#!/usr/bin/env python3
# Run explicitly confirmed local schema migrations only after verified backup.
"""Preview without writes, release for consent, then revalidate under the writer."""

from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import uuid4

from compute_ops.core.state.backup_media import BackupMedia
from compute_ops.core.state.locks import writer
from compute_ops.core.state.migration_apply import apply_migration
from compute_ops.core.state.migration_preview import (
    MigrationPreview,
    inspect_candidate,
    migration_writer,
)
from compute_ops.core.state.migration_source import MigrationRequest
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.sighting_migration import SIGHTING_CHANGES, SIGHTING_STEP

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.state.migration_atomic import MigrationStep
    from compute_ops.core.state.pin_files import Reader


@dataclass(frozen=True, slots=True)
class MigrationResult:
    """An absent, current, declined or successfully migrated installation.

    ``backup`` is the verified backup actually published, only for "migrated".
    """

    outcome: str
    preview: MigrationPreview | None = None
    backup: Path | None = None


@dataclass(frozen=True, slots=True)
class Recipe:
    """A trusted step paired with its operator-visible change summary."""

    step: MigrationStep
    changes: str


def migrate_state(
    root: Path,
    confirm: Callable[[MigrationPreview], bool],
    reader: Reader,
    *,
    media: BackupMedia | None = None,
) -> MigrationResult:
    """Inspect local state and, once confirmed, upgrade schema version 1."""
    upgrade = Recipe(SIGHTING_STEP, SIGHTING_CHANGES)
    return _migrate(root, confirm, reader, media or BackupMedia(), upgrade)


def _migrate(
    root: Path,
    confirm: Callable[[MigrationPreview], bool],
    reader: Reader,
    media: BackupMedia,
    recipe: Recipe | None,
) -> MigrationResult:
    with migration_writer(root) as owner:
        step = None if recipe is None else recipe.step
        inspection = None if owner is None else inspect_candidate(owner, step)
        if owner is None or inspection is None:
            return MigrationResult("absent")
        database, expected = inspection
        if recipe is None or expected.schema_version != recipe.step.source_version:
            return MigrationResult("current")
        selected = owner.root
        backup = selected / "backups" / f"backup-migration-{uuid4().hex}"
        plan = MigrationPreview(
            database,
            expected.schema_version,
            recipe.step.target_version,
            recipe.changes,
            backup,
        )
    if not confirm(plan):
        return MigrationResult("declined", plan)
    with writer(root) as owner:
        if owner.root != selected or inspect_candidate(owner, recipe.step) != (
            database,
            expected,
        ):
            message = "Migration source changed after confirmation; refresh the preview"
            raise StateError(message)
        request = MigrationRequest(recipe.step.read_source, expected, backup.name)
        saved = apply_migration(owner, recipe.step, request, reader, media)
    return MigrationResult("migrated", plan, saved)
