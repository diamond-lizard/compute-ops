#!/usr/bin/env python3
# The versioned backup manifest model; imported, never run.
"""Everything a backup declares about its source at capture, as digests only."""

from typing import Annotated

from pydantic import Field, ValidationInfo, field_validator

from compute_ops.core.state.backup_manifest_records import (
    Discrepancy,
    PinRecord,
    TableEvidence,
    ordering_key,
)
from compute_ops.core.state.backup_manifest_types import (
    MAX_ENTRIES,
    Count,
    Digest,
    FormatVersion,
    InstallationId,
    Revision,
    SqliteVersion,
    Strict,
    require_ascending,
)

type Entries[T] = Annotated[list[T], Field(max_length=MAX_ENTRIES)]


class BackupManifest(Strict):
    """Captured evidence; later checks compare it with the staged copy.

    ``tables`` are sorted by name, ``pins`` by slot and ``discrepancies`` by
    slot then kind. Pins and discrepancies are not cross-checked, so
    contradictory evidence stays representable.
    """

    format_version: FormatVersion
    application_id: SqliteVersion
    schema_version: SqliteVersion
    installation_id: InstallationId
    revision: Revision
    bindings: Digest
    tables: Entries[TableEvidence]
    database_size: Count
    database_digest: Digest
    pins: Entries[PinRecord]
    discrepancies: Entries[Discrepancy]

    @field_validator("tables", "pins", "discrepancies")
    @classmethod
    def _ordered[E: PinRecord | TableEvidence | Discrepancy](
        cls, entries: list[E], info: ValidationInfo
    ) -> list[E]:
        require_ascending([ordering_key(e) for e in entries], str(info.field_name))
        return entries
