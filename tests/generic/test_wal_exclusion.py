#!/usr/bin/env python3
# Prove writer and checkpoint exclusion through actual SQLite close with make pytest.
"""Neither a second process nor another grant from the same W may overlap."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from state_support import SECOND
from wal_support import expect, fresh, running, sidecar

from compute_ops.core.state.bindings import account_id
from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.installation import (
    Installation,
    guarded_installation,
    installation,
)
from compute_ops.core.state.installation_guard import Guard, installation_guard
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path


def test_external_writer_excluded_through_checkpoint_and_close(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = fresh(root)
    phases = (b"commit", b"committed", b"checkpoint", b"closing", b"closed")
    with running(root, first, crash=False) as channel:
        for event in phases:
            expect(channel, event)
            _compete(root, event)
            channel.send_bytes(event)
    with writer(root) as owner, installation(root, owner) as tree, snapshot(tree) as db:
        assert stamp(db) == replace(first, revision=3)
        assert account_id(db, "third") == SECOND.account_id


def _compete(root: Path, event: bytes) -> None:
    with pytest.raises(WriterBusyError), writer(root):
        pytest.fail("a second writer entered before close")
    if event == b"closing":
        assert sidecar(root, "-wal").stat().st_size > 0
    if event == b"closed":
        assert not sidecar(root, "-wal").exists()


def test_shared_writer_cannot_open_a_second_connection(tmp_path: Path) -> None:
    root = tmp_path / "state"
    first = fresh(root)
    with (
        writer(root) as owner,
        installation_guard(root, exclusive=owner) as guard,
        guarded_installation(guard, owner) as one,
        guarded_installation(guard, owner) as two,
    ):
        with connection(one.path, one) as held:
            _refuse_writer(two)
            result = held.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            assert result == (0, 0, 0)
            _refuse_writer(one)
            _no_switch(guard)
        with connection(two.path, two) as successor:
            assert stamp(successor) == first


def _no_switch(guard: Guard) -> None:
    with pytest.raises(StateError, match="already open"):
        native_filesystem().switch(guard, "stage", "active", Move.EXCHANGE)


def _refuse_writer(tree: Installation) -> None:
    with pytest.raises(StateError, match="already open"), connection(tree.path, tree):
        pytest.fail("a second connection was handed to the same writer")


def test_independent_areas_have_independent_slots(tmp_path: Path) -> None:
    left, right = tmp_path / "left", tmp_path / "right"
    a, b = fresh(left), fresh(right)
    with (
        writer(left) as first,
        writer(right) as second,
        installation(left, first) as one,
        installation(right, second) as two,
        connection(one.path, one) as db,
        connection(two.path, two) as other,
    ):
        assert stamp(db) == a
        assert stamp(other) == b
