#!/usr/bin/env python3
# Describe a caller-admitted source schema and the preview it must still match.
"""The evidence callable is trusted migration code; nothing here widens backups."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.state.backup_snapshot_evidence import (
        SchemaEvidence,
        SnapshotEvidence,
    )


@dataclass(frozen=True, slots=True)
class MigrationRequest:
    """One admitted-schema backup, previewed before anything is created.

    ``evidence`` must admit exactly one catalog, application id and version,
    and validate integrity and bindings, inside the open transaction it is
    given. ``expected`` is the preview, which must equal what the backup
    captures from its own source snapshot before any directory is made.
    ``final`` names the one component published under the default backups
    directory of the state root.
    """

    evidence: SchemaEvidence
    expected: SnapshotEvidence
    final: str
