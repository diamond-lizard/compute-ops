#!/usr/bin/env python3
# Verify the marker and SQLite installation in the actual operation transaction.
"""Check durable authority even when two installations have equal revisions."""

import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest
from installation_support import install
from state_support import ACCOUNT, SECOND

from vast_engine.state.connections import connection
from vast_engine.state.database import change, snapshot
from vast_engine.state.installation import installation
from vast_engine.state.installation_files import DATABASE
from vast_engine.state.installation_probe import inspect_installation
from vast_engine.state.layout_entries import MARKER, RECEIPT
from vast_engine.state.locks import writer
from vast_engine.state.publication_receipt import Stable, marker
from vast_engine.state.recovery import RestoreReceipt
from vast_engine.state.restoration import stage_recovery
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence, observe
from vast_engine.state.transactions import transaction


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


def test_v1_requires_the_vast_owner(tmp_path: Path) -> None:
    install(tmp_path, SECOND)
    with pytest.raises(StateError, match="Vast binding"):
        inspect_installation(tmp_path)


@pytest.mark.parametrize(("version", "message"), [(0, "Older"), (2, "Newer")])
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
    assert "1" in str(failure.value)
