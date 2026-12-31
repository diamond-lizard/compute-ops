#!/usr/bin/env python3
# Verify the marker and SQLite installation in the actual operation transaction.
"""Check durable authority even when two installations have equal revisions."""

import sqlite3
from contextlib import closing
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from installation_support import install
from state_support import ACCOUNT

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication_receipt import Stable, marker
from compute_ops.core.state.recovery import RestoreReceipt
from compute_ops.core.state.restoration import stage_recovery
from compute_ops.core.state.schema import SCHEMA_VERSION, StateError
from compute_ops.core.state.snapshots import local_evidence, observe
from compute_ops.core.state.transactions import transaction

if TYPE_CHECKING:
    from pathlib import Path


def test_foreign_database_refused_even_with_its_own_stamp(tmp_path: Path) -> None:
    actual = install(tmp_path)
    active = tmp_path / "active"
    foreign = uuid4().hex
    (active / MARKER).write_bytes(marker(foreign))
    (tmp_path / RECEIPT).write_bytes(Stable(foreign).encode())
    with pytest.raises(StateError, match="marker"):
        observe(tmp_path)
    with pytest.raises(StateError, match="marker"):
        local_evidence(tmp_path)
    with writer(tmp_path) as owner, installation(tmp_path, owner) as tree:
        with (
            pytest.raises(StateError, match="marker"),
            change(tree.path, tree, actual, ACCOUNT),
        ):
            pytest.fail("foreign write was admitted")
        with (
            connection(tree.path, tree) as db,
            pytest.raises(StateError, match="marker"),
            transaction(db, actual),
        ):
            pytest.fail("direct transaction ignored the marker")
    (active / MARKER).write_bytes(marker(actual.installation_id))
    (tmp_path / RECEIPT).write_bytes(Stable(actual.installation_id).encode())
    assert local_evidence(tmp_path).observed == actual


def test_no_bare_or_aliased_live_reads(tmp_path: Path) -> None:
    install(tmp_path)
    path = tmp_path / "active" / DATABASE
    alias = tmp_path / "redirect"
    alias.symlink_to(path)
    link = tmp_path / "hardlink"
    link.hardlink_to(path)
    for candidate in (path, alias, link):
        with pytest.raises(StateError, match=r"guarded|alias"), snapshot(candidate):
            pytest.fail("an unguarded path identified an active database")


def test_reidentification_requires_private_stage(tmp_path: Path) -> None:
    first = install(tmp_path)
    with (
        writer(tmp_path) as owner,
        installation(tmp_path, owner, exclusive=True) as tree,
        connection(tree.path, tree) as db,
        pytest.raises(StateError, match="private staging"),
    ):
        stage_recovery(db, first, RestoreReceipt("copy", 100))
    assert inspect_installation(tmp_path).observed == first


@pytest.mark.parametrize(
    ("version", "message"), [(0, "Older"), (SCHEMA_VERSION + 1, "Newer")]
)
def test_unsupported_schema_reports_both_versions(
    tmp_path: Path,
    version: int,
    message: str,
) -> None:
    install(tmp_path)
    path = tmp_path / "active" / DATABASE
    with closing(sqlite3.connect(path, autocommit=True)) as db:
        db.execute(f"PRAGMA user_version = {version}")
    with pytest.raises(StateError, match=message) as failure:
        inspect_installation(tmp_path)
    assert str(version) in str(failure.value)
    assert str(SCHEMA_VERSION) in str(failure.value)
