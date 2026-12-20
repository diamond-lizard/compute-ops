#!/usr/bin/env python3
# Verify post-switch SQL failures preserve the durable mapping with make check.
"""Preflight, uncertain publication and unrelated code faults are distinct."""

import sqlite3
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from publication_barrier_support import ReceiptBarrier
from publication_sql_support import Denial, publish

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout_entries import MARKER, RECEIPT
from compute_ops.core.state.locks import writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication import finish_publication
from compute_ops.core.state.publication_receipt import Phase, Stable, Switch, marker
from compute_ops.core.state.publication_switch import UncertainPublicationError

if TYPE_CHECKING:
    from contextlib import AbstractContextManager
    from pathlib import Path

    from compute_ops.core.state.installation import Installation


@pytest.mark.parametrize(
    ("operation", "target"),
    [
        (sqlite3.SQLITE_READ, "pending_recovery"),
        (sqlite3.SQLITE_PRAGMA, "integrity_check"),
        (sqlite3.SQLITE_PRAGMA, "foreign_key_check"),
        (sqlite3.SQLITE_READ, "history_delete_try"),
        (sqlite3.SQLITE_TRANSACTION, "COMMIT"),
    ],
)
def test_failed_confirmation_keeps_both_trees(
    tmp_path: Path, operation: int, target: str
) -> None:
    root = tmp_path / "state"
    first = install(root)
    effects = ReceiptBarrier(root, blocked=False)
    denial = Denial(operation, target)
    with pytest.raises(UncertainPublicationError, match="inspect") as caught:
        publish(root, first, effects.storage(), denial.read)
    assert denial.refused
    assert isinstance(caught.value.__cause__, sqlite3.DatabaseError)
    pending = inspect_installation(root).layout.receipt
    assert isinstance(pending, Switch)
    assert pending.phase is Phase.PREPARED
    assert pending.outgoing == first.installation_id
    old = root / f"stage-{pending.token}"
    assert (old / MARKER).read_bytes() == marker(first.installation_id)
    assert (root / "active" / MARKER).read_bytes() == marker(pending.incoming)
    with writer(root) as owner:
        result = finish_publication(owner, effects.storage())
        assert result is not None
        assert result.installation_id == pending.incoming
        assert finish_publication(owner, effects.storage()) == result
    assert effects.moves == [Move.EXCHANGE]
    assert not old.exists()
    assert (root / RECEIPT).read_bytes() == Stable(pending.incoming).encode()


def test_staging_sql_failure_is_not_a_switch(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = install(root)
    effects = ReceiptBarrier(root, blocked=False)
    denial = Denial(sqlite3.SQLITE_PRAGMA, "integrity_check", staged=True)
    with pytest.raises(sqlite3.DatabaseError):
        publish(root, first, effects.storage(), denial.read)
    assert denial.refused
    assert not effects.moves
    assert (root / RECEIPT).read_bytes() == Stable(first.installation_id).encode()
    assert (root / "active" / MARKER).read_bytes() == marker(first.installation_id)


def test_programming_fault_is_not_a_storage_error(tmp_path: Path) -> None:
    def broken(grant: Installation) -> AbstractContextManager[sqlite3.Connection]:
        if grant.path.parent.name != "active":
            return snapshot(grant)
        message = "invalid reader contract"
        raise TypeError(message)

    root = tmp_path / "state"
    first = install(root)
    effects = ReceiptBarrier(root, blocked=False)
    with pytest.raises(TypeError, match="invalid reader contract"):
        publish(root, first, effects.storage(), broken)
    assert effects.moves == [Move.EXCHANGE]
