#!/usr/bin/env python3
# Detect backup versions this release cannot restore; imported, never run.
"""Report detected and supported versions before any content is trusted."""

import struct
from typing import TYPE_CHECKING, Final

from compute_ops.core.state.backup_manifest_codec import (
    parse_document,
    validate_manifest,
)
from compute_ops.core.state.backup_manifest_types import FORMAT_VERSION
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.restore_verify_errors import (
    APPLICATION,
    FORMAT,
    SCHEMA,
    IncompatibleBackupError,
)
from compute_ops.core.state.schema import APPLICATION_ID, SCHEMA_VERSION, StateError

if TYPE_CHECKING:
    from compute_ops.core.state.backup_manifest import BackupManifest

_MAGIC: Final = b"SQLite format 3\x00"
_HEADER: Final = struct.Struct(">60xi4xi")
_FIELDS: Final = (
    ("format_version", FORMAT, FORMAT_VERSION),
    ("application_id", APPLICATION, APPLICATION_ID),
    ("schema_version", SCHEMA, SCHEMA_VERSION),
)


def _require_supported(document: object) -> None:
    if not isinstance(document, dict):
        return
    for key, what, supported in _FIELDS:
        value = document.get(key)
        if type(value) is int and value != supported:
            raise IncompatibleBackupError(what, value, supported)


def read_manifest(data: bytes) -> BackupManifest:
    """Decode manifest bytes, naming unsupported versions before field errors.

    A hostile duplicate key cannot choose the version it is judged by, and a
    future format with unknown fields is incompatible rather than invalid.
    """
    document = parse_document(data)
    _require_supported(document)
    return validate_manifest(document)


def require_database_header(head: bytes) -> None:
    """Refuse a database whose header contradicts the manifest already accepted.

    The manifest passed the version checks, so a different header is evidence
    that disagrees with it, not a backup from another release. SQLite is not
    opened.
    """
    if len(head) < _HEADER.size or not head.startswith(_MAGIC):
        message = "Backup database is not a SQLite database file"
        raise StateError(message)
    schema, application = _HEADER.unpack_from(head)
    if (application, schema) != (APPLICATION_ID, SCHEMA_VERSION):
        message = (
            f"Backup database header declares application ID {application} and "
            f"schema version {schema}, contradicting its manifest"
        )
        raise SnapshotMismatchError(message)
