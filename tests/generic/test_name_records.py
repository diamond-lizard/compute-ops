#!/usr/bin/env python3
# Check with make pytest which local records take a name and what may be saved.
"""Real tables of one disposable database; every one keeps its names in use."""

from dataclasses import replace
from typing import TYPE_CHECKING
from uuid import uuid4

import pytest
from attempt_support import EMPTY_PINS, INSTANCE, POLICY, prepared
from state_support import ACCOUNT, new_id, observed, staged

from compute_ops.core.labels import tool_label
from compute_ops.core.state.connections import connection
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.database import change, snapshot
from compute_ops.core.state.dispatch import start_rental
from compute_ops.core.state.history import archive
from compute_ops.core.state.names import CheckedName, recorded_name
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.resources import Observation, Target
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp, transaction
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from pathlib import Path


def test_live_and_archived_attempts_keep_their_names(tmp_path: Path) -> None:
    path, owner, _ = staged(tmp_path)
    with connection(path, owner) as db:
        with transaction(db, stamp(db)):
            old = start_rental(new_id(db), ACCOUNT, POLICY, prepared(INSTANCE), 1)
            assert recorded_name(db, "vast", old.label)
            assert not recorded_name(db, "another", old.label)
            reject(db, ACCOUNT, old.attempt_id, Rejection.REFUSED, 2)
        archive(db, stamp(db), old.op_id, 3)
        assert db.execute("SELECT count(*) FROM attempt").fetchone() == (0,)
        assert recorded_name(db, "vast", old.label)


def _released(db: sqlite3.Connection, label: str) -> None:
    db.execute(
        "INSERT INTO attempt_release (attempt_id, provider, kind, label, "
        "released_at, reason) VALUES (?, 'vast', 'instance', ?, 1, 'quit')",
        (uuid4().hex, label),
    )


def test_releases_and_adopted_records_keep_their_names(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    released, adopted = "compute_ops_0000beef", "compute_ops_0000cafe"
    target = Target(ResourceId("vast", "9"), ResourceKind.INSTANCE, adopted)
    with change(path, owner, first, ACCOUNT) as db:
        _released(db, released)
        adopt_manual(db, ACCOUNT, Observation(target, 1, EMPTY_PINS), "compute_ops")
    with snapshot(path) as db:
        assert recorded_name(db, "vast", released)
        assert recorded_name(db, "vast", adopted)
        assert not recorded_name(db, "vast", "compute_ops_0000bee")


def test_a_name_recorded_since_its_check_is_not_saved(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    attempt_id = uuid4().hex
    name = CheckedName(attempt_id, tool_label(POLICY.prefix, attempt_id))
    with change(path, owner, first, ACCOUNT) as db:
        _released(db, name.label)
    before = observed(path)
    request = replace(prepared(INSTANCE), name=name)
    with (
        pytest.raises(StateError, match="already in local records"),
        change(path, owner, before, ACCOUNT) as db,
    ):
        start_rental(new_id(db), ACCOUNT, POLICY, request, 2)
    assert observed(path) == before


def test_a_name_of_another_prefix_is_not_saved(tmp_path: Path) -> None:
    path, owner, first = staged(tmp_path)
    attempt_id = uuid4().hex
    name = CheckedName(attempt_id, tool_label("other", attempt_id))
    request = replace(prepared(INSTANCE), name=name)
    with (
        pytest.raises(StateError, match="does not permit"),
        change(path, owner, first, ACCOUNT) as db,
    ):
        start_rental(new_id(db), ACCOUNT, POLICY, request, 1)
    assert observed(path) == first
