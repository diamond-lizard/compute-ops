#!/usr/bin/env python3
# Exercise damaged installation refusal without relying on application repair.
"""Preserve conflicting evidence for explicit, independently authorised recovery."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from installation_support import install

from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication_receipt import Stable
from compute_ops.core.state.schema import StateError, create_schema

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("directory", ["known-hosts", "operations"])
def test_missing_directory_is_not_recreated(tmp_path: Path, directory: str) -> None:
    install(tmp_path)
    path = tmp_path / "active" / directory
    path.rename(tmp_path / "preserved")
    with pytest.raises(StateError, match="Missing installation directory"):
        inspect_installation(tmp_path)
    assert not path.exists()


@pytest.mark.parametrize(
    ("statement", "message"),
    [
        ("PRAGMA application_id = 42", "Not a provisioning"),
        ("DROP TABLE installation", "catalog.* backup, choose .* new state directory"),
    ],
)
def test_corrupted_catalog_is_not_first_use(
    tmp_path: Path,
    statement: str,
    message: str,
) -> None:
    first = install(tmp_path)
    path = tmp_path / "active" / DATABASE
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute(statement)
    with installation_guard(tmp_path) as guard:
        assert inspect_layout(guard).active == first.installation_id
    with pytest.raises(StateError, match=message):
        inspect_installation(tmp_path)
    assert path.exists()


def test_managed_database_with_no_binding_is_not_initialised(tmp_path: Path) -> None:
    first = install(tmp_path)
    path = tmp_path / "active" / DATABASE
    path.unlink()
    path.touch(mode=0o600)
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute("PRAGMA journal_mode = WAL").fetchall()
        create_schema(db)
        db.execute("PRAGMA foreign_keys = OFF")
        sql = "INSERT INTO installation VALUES (1, ?, 1, 'vast')"
        db.execute(sql, (first.installation_id,))
    with pytest.raises(StateError, match="primary account binding"):
        inspect_installation(tmp_path)
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        assert db.execute("SELECT count(*) FROM binding").fetchone() == (0,)


def test_mixed_root_is_not_safe_for_a_creating_writer(tmp_path: Path) -> None:
    first = install(tmp_path)
    legacy = tmp_path / "instances.json"
    legacy.write_bytes(b"preserve")
    with pytest.raises(StateError, match="Legacy"), writer(tmp_path, create=True):
        pytest.fail("mixed state accepted")
    assert legacy.read_bytes() == b"preserve"
    assert (tmp_path / RECEIPT).read_bytes() == Stable(first.installation_id).encode()


def test_conflicting_witness_and_linked_marker_are_rejected(tmp_path: Path) -> None:
    install(tmp_path)
    marker = tmp_path / "active" / MARKER
    original = marker.read_bytes()
    (tmp_path / RECEIPT).write_bytes(Stable(uuid4().hex).encode())
    with pytest.raises(StateError, match="mismatched"):
        inspect_installation(tmp_path)
    (tmp_path / "alias").hardlink_to(marker)
    with pytest.raises(StateError, match="Unrecognised"):
        inspect_installation(tmp_path)
    assert marker.read_bytes() == original
