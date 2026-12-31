#!/usr/bin/env python3
# Refuse corrupted database bytes and manifest evidence that disagrees with them.
"""Digest, stamp, bindings, table and integrity failures; strict manifest limits."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING

import pytest
from restore_verify_support import (
    MANIFEST,
    make,
    patch_database,
    refuse,
    resign,
    rewrite,
)

from compute_ops.core.state.backup_manifest_codec import MAX_BYTES
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.backup_snapshot_files import NAME
from compute_ops.core.state.restore_verify_errors import IncompatibleBackupError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_flipped_database_byte_is_a_digest_mismatch(tmp_path: Path) -> None:
    fx = make(tmp_path)
    path = fx.backup / "snapshot.sqlite3"
    raw = bytearray(path.read_bytes())
    raw[-1] ^= 0xFF
    path.write_bytes(bytes(raw))
    refuse(fx, SnapshotMismatchError, "bytes differ")


@pytest.mark.parametrize(
    "update", [{"revision": 2}, {"installation_id": "0" * 32}], ids=str
)
def test_stale_or_foreign_manifest_stamp_is_refused(
    tmp_path: Path, update: dict[str, object]
) -> None:
    fx = make(tmp_path)
    rewrite(fx, **update)
    refuse(fx, SnapshotMismatchError, "stale")


def test_manifest_bindings_digest_must_match_the_database(tmp_path: Path) -> None:
    fx = make(tmp_path)
    rewrite(fx, bindings="0" * 64)
    refuse(fx, SnapshotMismatchError, "differs from its manifest")


def test_manifest_table_digest_must_match_the_database(tmp_path: Path) -> None:
    fx = make(tmp_path)
    first = fx.manifest.tables[0].model_copy(update={"digest": "0" * 64})
    rewrite(fx, tables=[first, *fx.manifest.tables[1:]])
    refuse(fx, SnapshotMismatchError, "differs from its manifest")


def test_internally_corrupt_database_with_matching_digest_is_refused(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    size = (fx.backup / "snapshot.sqlite3").stat().st_size
    patch_database(fx, 4096, b"\xff" * (size - 4096))
    assert not isinstance(refuse(fx, StateError, "."), IncompatibleBackupError)


def test_changed_catalog_at_the_current_version_says_to_choose_another(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    with closing(sqlite3.connect(fx.backup / NAME)) as db:
        db.execute("ALTER TABLE binding ADD COLUMN unexpected TEXT")
        db.commit()
    resign(fx)
    error = refuse(fx, StateError, "If this is a backup, choose another one")
    assert not isinstance(error, IncompatibleBackupError)


def test_duplicate_keys_are_refused_before_any_version_diagnostic(
    tmp_path: Path,
) -> None:
    fx = make(tmp_path)
    path = fx.backup / MANIFEST
    raw = path.read_bytes()
    path.write_bytes(raw.replace(b'"revision":', b'"format_version":2,"revision":', 1))
    assert not isinstance(refuse(fx, StateError, "duplicate"), IncompatibleBackupError)


def test_oversized_manifest_is_refused(tmp_path: Path) -> None:
    fx = make(tmp_path)
    (fx.backup / MANIFEST).write_bytes(b" " * (MAX_BYTES + 1))
    refuse(fx, StateError, "too large")
