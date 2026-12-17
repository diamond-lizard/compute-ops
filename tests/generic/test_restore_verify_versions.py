#!/usr/bin/env python3
# Report detected and supported versions for backups this release cannot restore.
"""Unsupported means refused with both versions named; nothing is migrated."""

import json
from typing import TYPE_CHECKING

import pytest
from restore_verify_support import MANIFEST, make, patch_database, refuse, rewrite

from vast_engine.state.restore_verify_errors import IncompatibleBackupError
from vast_engine.state.schema import StateError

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


def test_older_format_points_at_a_compatible_release_and_migrate_state(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    _document(fx, format_version=0)
    error = _refused(fx)
    assert (error.detected, error.supported) == (0, 1)
    assert "migrate-state" in str(error)


@pytest.mark.parametrize(
    ("field", "value"), [("schema_version", 2), ("application_id", 7)]
)
def test_manifest_schema_and_application_mismatch_are_incompatible(
    tmp_path: Path, field: str, value: int
) -> None:
    fx = make(tmp_path)
    rewrite(fx, **{field: value})
    assert _refused(fx).detected == value


@pytest.mark.parametrize("version", [0, 2])
def test_database_header_schema_mismatch_reports_the_detected_version(
    tmp_path: Path, version: int
) -> None:
    fx = make(tmp_path)
    patch_database(fx, 60, version.to_bytes(4, "big"))
    error = _refused(fx)
    assert (error.what, error.detected, error.supported) == (
        "database schema version",
        version,
        1,
    )


def test_database_with_another_application_id_is_incompatible(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    patch_database(fx, 68, (7).to_bytes(4, "big"))
    assert _refused(fx).what == "application ID"


def test_database_without_a_sqlite_header_is_refused_without_opening_it(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    patch_database(fx, 0, b"not a sqlite database")
    error = refuse(fx, StateError, "not a SQLite")
    assert not isinstance(error, IncompatibleBackupError)
