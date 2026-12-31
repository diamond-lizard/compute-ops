#!/usr/bin/env python3
# Report detected and supported versions for backups this release cannot restore.
"""Unsupported means refused with both versions named; nothing is migrated."""

import json
from typing import TYPE_CHECKING

import pytest
from restore_verify_support import MANIFEST, make, patch_database, refuse, rewrite

from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.restore_verify_errors import IncompatibleBackupError
from compute_ops.core.state.schema import SCHEMA_VERSION, StateError

if TYPE_CHECKING:
    from pathlib import Path

    from restore_verify_support import Fixture


def _refused(fx: Fixture) -> IncompatibleBackupError:
    error = refuse(fx, IncompatibleBackupError, "Unsupported backup")
    assert isinstance(error, IncompatibleBackupError)
    return error


def _document(fx: Fixture, **update: object) -> None:
    document = json.loads((fx.backup / MANIFEST).read_bytes())
    (fx.backup / MANIFEST).write_text(json.dumps({**document, **update}) + "\n")


def test_newer_format_with_unknown_fields_is_incompatible_not_invalid(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    _document(fx, format_version=2, future_field=[1])
    error = _refused(fx)
    assert (error.what, error.detected, error.supported) == ("format version", 2, 1)
    assert "newer release" in str(error)


def test_older_format_points_at_a_compatible_release(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    _document(fx, format_version=0)
    error = _refused(fx)
    assert (error.detected, error.supported) == (0, 1)
    assert "the release that made it or another compatible release" in str(error)
    assert "migrate-state" not in str(error)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("schema_version", 1),
        ("schema_version", 2),
        ("schema_version", 3),
        ("schema_version", 4),
        ("schema_version", SCHEMA_VERSION - 1),
        ("schema_version", SCHEMA_VERSION + 1),
        ("application_id", 7),
    ],
)
def test_manifest_schema_and_application_mismatch_are_incompatible(
    tmp_path: Path, field: str, value: int
) -> None:
    fx = make(tmp_path)
    rewrite(fx, **{field: value})
    assert _refused(fx).detected == value


@pytest.mark.parametrize(("offset", "value"), [(60, 0), (60, 1), (68, 7)])
def test_database_header_contradicting_the_manifest_is_an_evidence_mismatch(
    tmp_path: Path, offset: int, value: int
) -> None:
    fx = make(tmp_path)
    patch_database(fx, offset, value.to_bytes(4, "big"))
    error = refuse(fx, SnapshotMismatchError, "contradicting its manifest")
    assert not isinstance(error, IncompatibleBackupError)
    assert str(value) in str(error)


def test_database_without_a_sqlite_header_is_refused_without_opening_it(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    patch_database(fx, 0, b"not a sqlite database")
    error = refuse(fx, StateError, "not a SQLite")
    assert not isinstance(error, IncompatibleBackupError)
